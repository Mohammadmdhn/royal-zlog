#!/usr/bin/env python3
"""Royal Z-Log: only GET telemetry; never issues printer commands."""
import argparse, datetime as dt, json, math, os, pathlib, signal, sys, tempfile, time
from urllib.request import build_opener, ProxyHandler, Request, HTTPRedirectHandler
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit, quote
VERSION="0.1.0"
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*a,**kw): return None
OPENER=build_opener(ProxyHandler({}),NoRedirect())
QUERY="/printer/objects/query?print_stats&gcode_move&motion_report&virtual_sdcard&toolhead"
def now(): return dt.datetime.now(dt.timezone.utc).isoformat()
def number(x):
    return float(x) if isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x) else None
def axis(v,i):
    return number(v[i]) if isinstance(v,(list,tuple)) and len(v)>i else None
def get(base,path,timeout=4):
    u=urlsplit(base)
    if u.scheme not in ("http","https") or not u.hostname or u.username or u.password or u.query or u.fragment:
        raise ValueError("Invalid Moonraker URL")
    with OPENER.open(Request(base.rstrip("/") + path,method="GET"),timeout=timeout) as r:
        return json.load(r)["result"]
def atomic(path,obj):
    data=(json.dumps(obj,ensure_ascii=False,allow_nan=False,indent=2)+"\n").encode()
    fd,tmp=tempfile.mkstemp(prefix=".zlog-",dir=path.parent)
    try:
        with os.fdopen(fd,"wb") as w:
            w.write(data); w.flush(); os.fsync(w.fileno())
        os.replace(tmp,path)
        d=os.open(path.parent,os.O_RDONLY)
        try: os.fsync(d)
        finally: os.close(d)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
def load(path):
    try: return json.loads(path.read_text(encoding="utf-8"))
    except (OSError,ValueError): return None
def board_model():
    for path in ("/proc/device-tree/model","/sys/firmware/devicetree/base/model"):
        try: return pathlib.Path(path).read_bytes().strip(b"\0").decode(errors="replace")
        except OSError: pass
    return os.uname().machine if hasattr(os,"uname") else "unknown"
def discover(base):
    info=get(base,"/printer/info")
    roots={x["name"]:x["path"] for x in get(base,"/server/files/roots")}
    for name in ("config","gcodes"):
        if name not in roots or not pathlib.Path(roots[name]).is_absolute():
            raise ValueError("Moonraker did not return an absolute "+name+" root")
    return {"board":board_model(),"hostname":info.get("hostname"),"klipper_state":info.get("state"),
            "klipper_path":info.get("klipper_path"),"config_file":info.get("config_file"),
            "moonraker":base,"roots":roots}
def read_sample(base):
    s=get(base,QUERY)
    v=s["status"]
    p=v.get("print_stats",{}); g=v.get("gcode_move",{}); m=v.get("motion_report",{})
    return {"at_utc":now(),"eventtime":number(s.get("eventtime")),"filename":p.get("filename") or "",
        "state":p.get("state","unknown"),"duration_s":number(p.get("print_duration")),
        "filament_mm":number(p.get("filament_used")),
        "gcode_z_mm":axis(g.get("gcode_position"),2),
        "commanded_frame_z_mm":axis(g.get("position"),2),
        "live_frame_z_mm":axis(m.get("live_position"),2),
        "live_e_mm":axis(m.get("live_position"),3),"live_velocity":number(m.get("live_velocity")),
        "live_extruder_velocity":number(m.get("live_extruder_velocity")),
        "file_position":number(v.get("virtual_sdcard",{}).get("file_position")),
        "current_layer":p.get("info",{}).get("current_layer"),
        "homed_axes":v.get("toolhead",{}).get("homed_axes","")}
class Logger:
    def __init__(self,root,printer):
        self.root=pathlib.Path(root); self.root.mkdir(parents=True,exist_ok=True)
        self.printer=printer; self.last=load(self.root/"latest.json")
        self.last_state=None; self.prev=None; self.last_write=0.0
        self.job=self.last.get("job_key") if self.last else None
    def write(self,s):
        # Keep last printing checkpoint after pause, completed, shutdown and standby.
        # Avoid storing homing/parking heights as recoverable print heights.
        state=s["state"]; active=state=="printing" and bool(s["filename"])
        if active and s["gcode_z_mm"] is not None:
            duration=s.get("duration_s")
            new=(self.last is None or s["filename"]!=self.last.get("filename") or
                 (duration is not None and number(self.last.get("duration_s")) is not None
                  and duration+2<self.last["duration_s"]) or self.last_state in ("complete","completed","cancelled","error","standby"))
            if new:
                self.job=dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
                self.prev=None
            candidate=None if new else self.last.get("candidate") if self.last else None
            # A conservative observed-extrusion hint: commanded and interpolated Z
            # must be stable across consecutive samples; positive live extrusion + XY movement.
            # Not a sensor measurement, not guaranteed final completed layer.
            prev=self.prev
            if prev and all(s.get(k) is not None and prev.get(k) is not None for k in ("gcode_z_mm","live_frame_z_mm","commanded_frame_z_mm")):
                stable=abs(s["gcode_z_mm"]-prev["gcode_z_mm"])<0.015 and abs(s["live_frame_z_mm"]-prev["live_frame_z_mm"])<0.03 and abs(s["live_frame_z_mm"]-s["commanded_frame_z_mm"])<0.04
                if stable and (s.get("live_extruder_velocity") or 0)>0.05 and (s.get("live_velocity") or 0)>0.2:
                    candidate={"z_mm":s["gcode_z_mm"],"at_utc":s["at_utc"],"confidence":"observed_extrusion_hint"}
            old=self.last or {}
            changed=(new or old.get("gcode_z_mm")!=s["gcode_z_mm"] or (candidate or {}).get("z_mm")!=(old.get("candidate") or {}).get("z_mm"))
            t=time.monotonic()
            if changed or t-self.last_write>=30:
                record={**s,"schema":1,"printer":self.printer,"job_key":self.job,"candidate":candidate,
                        "warning":"Commanded Z may lead motion or be a Z-hop; confirm physical height."}
                # Atomic latest, plus bounded journal of sampled checkpoints.
                if (self.root/"z.log").exists() and (self.root/"z.log").stat().st_size>4*1024*1024:
                    os.replace(self.root/"z.log",self.root/"z.log.1")
                with (self.root/"z.log").open("a",encoding="utf-8") as f:
                    f.write(json.dumps(record,ensure_ascii=False,allow_nan=False)+"\n")
                    f.flush(); os.fsync(f.fileno())
                atomic(self.root/"latest.json",record)
                if new: atomic(self.root/("job-"+self.job+".json"),record)
                self.last=record; self.last_write=t
            self.prev=s
        else:
            self.prev=None
        if state!=self.last_state:
            if self.last: atomic(self.root/("job-"+self.last["job_key"]+".json"),self.last)
            self.last_state=state
            return True
        return False
def run(base,root,interval):
    root=pathlib.Path(root); root.mkdir(parents=True,exist_ok=True)
    identity=get(base,"/printer/info").get("hostname") or "unknown"
    logger=Logger(root,identity); last_health=0.0; last_error=None
    stop=False
    def finish(*_):
        nonlocal stop; stop=True
    signal.signal(signal.SIGTERM,finish); signal.signal(signal.SIGINT,finish)
    delay=interval
    while not stop:
        try:
            s=read_sample(base); changed=logger.write(s)
            t=time.monotonic()
            if changed or last_error or t-last_health>=30:
                atomic(root/"health.json",{"at_utc":now(),"ok":True,"state":s["state"],"printer":identity,"version":VERSION,
                    "gcode_z_available":s["gcode_z_mm"] is not None})
                last_health=t
            last_error=None; delay=interval
        except (OSError,ValueError,KeyError,TypeError) as e:
            msg=type(e).__name__+": "+str(e)[:300]
            if msg!=last_error or time.monotonic()-last_health>=30:
                print(msg,file=sys.stderr,flush=True)
                try: atomic(root/"health.json",{"at_utc":now(),"ok":False,"error":msg,"version":VERSION})
                except OSError: pass
                last_health=time.monotonic()
            last_error=msg; delay=min(30,max(2,delay*2))
        time.sleep(delay)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("discover","doctor","run"))
    p.add_argument("--url",default="http://127.0.0.1:7125")
    p.add_argument("--output",type=pathlib.Path)
    p.add_argument("--interval",type=float,default=1.0)
    a=p.parse_args()
    try:
        if a.action=="run":
            if not a.output or not math.isfinite(a.interval) or not 0.5<=a.interval<=10: p.error("valid output and interval 0.5–10s required")
            run(a.url,a.output,a.interval)
        else:
            res=discover(a.url); s=read_sample(a.url); res["sample"]=s
            if a.action=="doctor":
                if a.output: res["health"]=load(a.output/"health.json"); res["last_checkpoint"]=load(a.output/"latest.json")
                res["ready_to_install"]=res["klipper_state"]=="ready" and s["state"] not in ("printing","paused","unknown") and s["gcode_z_mm"] is not None
            print(json.dumps(res,ensure_ascii=False,indent=2))
    except (OSError,ValueError,KeyError,TypeError) as e:
        print("Z-Log: "+str(e),file=sys.stderr); return 1
    return 0
if __name__=="__main__": sys.exit(main())
