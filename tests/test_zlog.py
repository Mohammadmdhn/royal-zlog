import json, pathlib, tempfile, unittest, sys, math
from unittest.mock import patch
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
import zlog
def sample(z=74.4,state="printing",name="Q1.gcode",duration=100,vel=10,ev=1,live=None):
    return {"at_utc":zlog.now(),"eventtime":1,"filename":name,"state":state,"duration_s":duration,
            "filament_mm":10,"gcode_z_mm":z,"commanded_frame_z_mm":z-0.2,"live_frame_z_mm":z-0.2 if live is None else live,
            "live_e_mm":1,"live_velocity":vel,"live_extruder_velocity":ev,"file_position":100,"current_layer":None,"homed_axes":"xyz"}
class T(unittest.TestCase):
    def setUp(self):
        self.d=tempfile.TemporaryDirectory(); self.p=pathlib.Path(self.d.name); self.l=zlog.Logger(self.p,"test")
    def tearDown(self): self.d.cleanup()
    def latest(self): return json.loads((self.p/"latest.json").read_text())
    def test_idle_no_record(self):
        self.l.write(sample(state="standby")); self.assertFalse((self.p/"latest.json").exists())
    def test_persistence(self):
        self.l.write(sample()); self.assertEqual(self.latest()["gcode_z_mm"],74.4)
        l=zlog.Logger(self.p,"test"); self.assertEqual(l.last["gcode_z_mm"],74.4)
    def test_motion_hint(self):
        self.l.write(sample()); self.l.write(sample()); self.assertEqual(self.latest()["candidate"]["z_mm"],74.4)
    def test_hop_raw_only(self):
        self.l.write(sample()); self.l.write(sample()); self.l.write(sample(74.8,ev=0))
        self.assertEqual(self.latest()["gcode_z_mm"],74.8); self.assertEqual(self.latest()["candidate"]["z_mm"],74.4)
    def test_parking_not_overwrite(self):
        self.l.write(sample()); self.l.write(sample(150,state="complete")); self.assertEqual(self.latest()["gcode_z_mm"],74.4)
    def test_paused_not_overwrite(self):
        self.l.write(sample()); self.l.write(sample(150,state="paused")); self.assertEqual(self.latest()["gcode_z_mm"],74.4)
    def test_missing_z(self):
        self.l.write(sample()); s=sample();s["gcode_z_mm"]=None;self.l.write(s);self.assertEqual(self.latest()["gcode_z_mm"],74.4)
    def test_new_job_resets_candidate(self):
        self.l.write(sample());self.l.write(sample());self.l.write(sample(2,name="new.gcode",duration=0));self.assertIsNone(self.latest()["candidate"])
    def test_same_file_new_duration(self):
        self.l.write(sample()); a=self.latest()["job_key"];self.l.write(sample(0.2,duration=1));self.assertNotEqual(a,self.latest()["job_key"])
    def test_restart_same_job(self):
        self.l.write(sample());a=self.latest()["job_key"]; zlog.Logger(self.p,"test").write(sample(75,duration=110));self.assertEqual(a,self.latest()["job_key"])
    def test_no_fake_candidate_from_queue(self):
        self.l.write(sample(live=73));self.l.write(sample(live=73));self.assertIsNone(self.latest()["candidate"])
    def test_archive_on_complete(self):
        self.l.write(sample());j=self.latest()["job_key"]; self.l.write(sample(200,state="complete"));self.assertEqual(json.loads((self.p/("job-"+j+".json")).read_text())["gcode_z_mm"],74.4)
    def test_atomic_preserves_when_invalid(self):
        self.l.write(sample());
        with self.assertRaises(ValueError): zlog.atomic(self.p/"latest.json",{"z":float("nan")})
        self.assertEqual(self.latest()["gcode_z_mm"],74.4)
    def test_discovery_uses_reported_paths(self):
        def fake(base,path):
            return {"hostname":"mock","state":"ready"} if path=="/printer/info" else [{"name":"config","path":"/opt/btt/data/config"},{"name":"gcodes","path":"/opt/btt/data/gcodes"}]
        with patch.object(zlog,"get",side_effect=fake):
            self.assertEqual(zlog.discover("http://127.0.0.1:7125")["roots"]["config"],"/opt/btt/data/config")
    def test_missing_roots_fails(self):
        with patch.object(zlog,"get",side_effect=[{"state":"ready"},[]]):
            with self.assertRaises(ValueError): zlog.discover("http://127.0.0.1:7125")
if __name__=="__main__":unittest.main()
