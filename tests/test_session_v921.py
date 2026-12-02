import unittest
import pandas as pd
from session_v921 import expected_session,closed_rows
class Sessions(unittest.TestCase):
 def test_morning(self): self.assertEqual(str(expected_session('2026-12-02T07:46:00+01:00').date()),'2026-12-01')
 def test_evening(self): self.assertEqual(str(expected_session('2026-12-02T19:00:00+01:00').date()),'2026-12-02')
 def test_weekend(self): self.assertEqual(str(expected_session('2026-12-05T08:00:00+01:00').date()),'2026-12-04')
 def test_holiday(self): self.assertEqual(str(expected_session('2026-12-25T19:00:00+01:00').date()),'2026-12-24')
 def test_partial(self):
  f=pd.DataFrame({'Close':[1,2,None],'Volume':[None,3,4]},index=pd.date_range('2026-11-30',periods=3)); r=closed_rows(f,pd.Timestamp('2026-12-01')); self.assertEqual(len(r),2); self.assertTrue(pd.isna(r.iloc[0].Volume))
