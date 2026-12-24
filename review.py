#!/usr/bin/env python3
"""Offline review UI. Reads files and height, exports review manifest only."""
import hashlib, json, math, os, pathlib, tempfile, threading, tkinter as tk
from tkinter import ttk, filedialog, messagebox
from urllib.parse import quote
from urllib.request import Request
from zlog import OPENER, get, now
LIMIT=512*1024*1024

def relative_gcode(name):
    p=pathlib.PurePosixPath(name)
    if not name or "\\" in name or p.is_absolute() or ".." in p.parts or p.suffix.lower()!=".gcode":
        raise ValueError("Select an exact relative .gcode file path.")
    return name

def review_manifest(path,z,source,log=None):
    if not math.isfinite(z) or not 0<=z<=10000: raise ValueError("Enter a nonnegative finite Z in mm.")
    p=pathlib.Path(path)
    if p.suffix.lower()!=".gcode" or not p.is_file(): raise ValueError("Select a G-code file.")
    h=hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""): h.update(chunk)
    return {"schema":1,"created_at":now(),"filename":p.name,"sha256":h.hexdigest(),"bytes":p.stat().st_size,
            "confirmed_height_mm":z,"height_source":source,"recorded_checkpoint":log,
            "warning":"Review only. Not a verified physical layer or executable recovery file."}

class App:
    def __init__(self,root):
        self.root=root; root.title("Royal Z-Log | بررسی بازیابی چاپ"); root.minsize(720,460)
        self.file=tk.StringVar(); self.url=tk.StringVar(value="http://127.0.0.1:7125")
        self.remote=tk.StringVar(); self.z=tk.StringVar(); self.note=tk.StringVar(value="فایل اصلی و ارتفاع را انتخاب کنید. هیچ فرمان چاپی اجرا نمی‌شود.")
        self.log=None; self.log_z=None; self.busy=False
        frame=ttk.Frame(root,padding=20); frame.pack(fill="both",expand=True); frame.columnconfigure(1,weight=1)
        ttk.Label(frame,text="Royal Z-Log | 0.1.0",font=("TkDefaultFont",20,"bold")).grid(row=0,column=0,columnspan=3,pady=10)
        def row(i,label,var,button=None,cmd=None):
            ttk.Label(frame,text=label).grid(row=i,column=2,sticky="e",pady=8)
            ttk.Entry(frame,textvariable=var).grid(row=i,column=1,sticky="ew",padx=8)
            if button: ttk.Button(frame,text=button,command=cmd).grid(row=i,column=0,sticky="ew")
        row(1,"فایل محلی G-code",self.file,"انتخاب فایل",self.local)
        row(2,"آدرس Moonraker",self.url,"خواندن Z-Log",self.remote_log)
        row(3,"نام فایل روی دستگاه",self.remote,"دریافت فایل",self.download)
        row(4,"ارتفاع Z (mm)",self.z,"بازکردن لاگ",self.local_log)
        ttk.Label(frame,textvariable=self.note,wraplength=650,foreground="#1c619a",justify="right").grid(row=5,column=0,columnspan=3,sticky="ew",pady=20)
        ttk.Button(frame,text="تأیید ارتفاع و ذخیره گزارش بررسی (JSON)",command=self.save).grid(row=6,column=0,columnspan=3,pady=10)
        ttk.Label(frame,text="این نسخه فقط ثبت و بررسی می‌کند؛ هیچ G-code جدید یا فرمان حرکتی ایجاد نمی‌شود.",wraplength=650).grid(row=7,column=0,columnspan=3,pady=5)
    def local(self):
        p=filedialog.askopenfilename(filetypes=[("G-code","*.gcode")])
        if p: self.file.set(p)
    def apply_log(self,d):
        if not isinstance(d,dict) or not d.get("filename"): raise ValueError("Missing or invalid job checkpoint.")
        raw=d.get("gcode_z_mm"); cand=(d.get("candidate") or {}).get("z_mm")
        self.log=d; self.log_z=cand if cand is not None else raw
        self.remote.set(d["filename"])
        self.z.set("" if self.log_z is None else str(self.log_z))
        self.note.set("فایل لاگ: "+d["filename"]+" | زمان: "+str(d.get("at_utc"))+" | Z خام: "+str(raw)+" | پیشنهاد: "+str(cand)+" (تخمینی؛ با کولیس بررسی کنید)")
    def local_log(self):
        p=filedialog.askopenfilename(filetypes=[("Z-Log JSON","*.json")])
        if p:
            try: self.apply_log(json.loads(pathlib.Path(p).read_text(encoding="utf-8")))
            except (OSError,ValueError,TypeError) as e: messagebox.showerror("Z-Log",str(e))
    def background(self,fn,done):
        if self.busy: return
        self.busy=True; self.note.set("در حال خواندن اطلاعات…")
        def work():
            try: value=fn()
            except Exception as e:
                self.root.after(0,lambda msg=str(e): self.failed(msg)); return
            self.root.after(0,lambda:self.success(done,value))
        threading.Thread(target=work,daemon=True).start()
    def failed(self,msg):
        self.busy=False; self.note.set("خطا: "+msg); messagebox.showerror("Z-Log",msg)
    def success(self,done,value):
        self.busy=False
        try: done(value)
        except Exception as e: self.failed(str(e))
    def remote_log(self):
        base=self.url.get().rstrip("/")
        def read():
            get(base,"/printer/info")
            with OPENER.open(Request(base+"/server/files/config/royal-zlog/latest.json",method="GET"),timeout=10) as r:
                return json.load(r)
        self.background(read,self.apply_log)
    def download(self):
        try: name=relative_gcode(self.remote.get())
        except ValueError as e: return messagebox.showerror("Z-Log",str(e))
        dest=filedialog.asksaveasfilename(initialfile=pathlib.PurePosixPath(name).name,defaultextension=".gcode")
        if not dest: return
        if pathlib.Path(dest).exists(): return messagebox.showerror("Z-Log","Choose a new filename; originals are not overwritten.")
        base=self.url.get().rstrip("/")
        def read():
            get(base,"/printer/info")
            fd,tmp=tempfile.mkstemp(prefix=".royal-download-",dir=pathlib.Path(dest).parent)
            try:
                with os.fdopen(fd,"wb") as w, OPENER.open(Request(base+"/server/files/gcodes/"+quote(name,safe="/"),method="GET"),timeout=30) as r:
                    n=0
                    while True:
                        block=r.read(1024*1024)
                        if not block: break
                        n+=len(block)
                        if n>LIMIT: raise ValueError("File exceeds 512 MiB limit.")
                        w.write(block)
                with open(dest,"xb") as f,open(tmp,"rb") as r:
                    for b in iter(lambda:r.read(1024*1024),b""): f.write(b)
                return dest
            finally:
                os.unlink(tmp)
        def done(p): self.file.set(p); self.note.set("فایل اصلی دانلود شد؛ بدون تغییر.")
        self.background(read,done)
    def save(self):
        if self.busy: return
        try:
            h=float(self.z.get()); path=self.file.get()
            match=bool(self.log and pathlib.Path(path).name==pathlib.PurePosixPath(self.log.get("filename","")).name)
            source="confirmed_log" if match and h==self.log_z else "manual"
            linked=self.log if match else None
            if not messagebox.askyesno("تأیید ارتفاع",f"ارتفاع {h} میلی‌متر برای {pathlib.Path(path).name} صرفاً به‌عنوان ورودی بررسی ثبت شود؟"): return
            out=filedialog.asksaveasfilename(defaultextension=".json",initialfile="recovery-review.json")
            if not out: return
            def work():
                d=review_manifest(path,h,source,linked)
                with open(out,"x",encoding="utf-8") as f: json.dump(d,f,ensure_ascii=False,indent=2)
                return out
            self.background(work,lambda p:self.note.set("گزارش بررسی ذخیره شد: "+p))
        except (ValueError,OSError) as e: messagebox.showerror("Z-Log",str(e))
def main():
    root=tk.Tk(); App(root); root.mainloop()
if __name__=="__main__": main()
