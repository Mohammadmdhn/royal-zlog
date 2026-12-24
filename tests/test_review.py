import pathlib,sys,tempfile,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
import review
class TestReview(unittest.TestCase):
 def test_manual(self):
  with tempfile.TemporaryDirectory() as td:
   p=pathlib.Path(td)/"Q1.gcode";p.write_bytes(b"; test only\n")
   d=review.review_manifest(p,74.4,"manual")
   self.assertEqual(d["confirmed_height_mm"],74.4)
   self.assertEqual(p.read_bytes(),b"; test only\n")
 def test_invalid_z(self):
  for z in (-1,float("nan"),float("inf")):
   with self.assertRaises(ValueError):review.review_manifest("x.gcode",z,"manual")
 def test_remote_path(self):
  self.assertEqual(review.relative_gcode("parts/Q1.gcode"),"parts/Q1.gcode")
  for name in ("../x.gcode","/x.gcode","abc.txt","foo\\bar.gcode"):
   with self.assertRaises(ValueError):review.relative_gcode(name)
if __name__=="__main__":unittest.main()
