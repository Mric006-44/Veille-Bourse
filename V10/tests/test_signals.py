import unittest,tempfile,json
from pathlib import Path
from signals import archive
class Signals(unittest.TestCase):
 def test_idempotent(self):
  with tempfile.TemporaryDirectory() as d:
   a=archive(d,'2026-12-01',{'ticker':'ITP.PA','stop':30},now='first')
   b=archive(d,'2026-12-01',{'stop':30,'ticker':'ITP.PA'},now='second')
   self.assertEqual(a,b);p=next(Path(d).rglob('*.json'));self.assertEqual(json.loads(p.read_text())['recorded_utc'],'first')
   self.assertNotEqual(a,archive(d,'2026-12-01',{'ticker':'ITP.PA','stop':29}))
 def test_explicit(self):
  with tempfile.TemporaryDirectory() as d:
   with self.assertRaises(ValueError):archive(d,'2026-12-01',{},'REAL_EXECUTION')
