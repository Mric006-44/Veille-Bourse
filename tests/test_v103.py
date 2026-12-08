import sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from v103_support import daily_metrics
class TestV103(unittest.TestCase):
    def test_daily(self):
        r={'donnees':{'identite':{'currency':'EUR','financialCurrency':'EUR','sharesOutstanding':100},'valorisation':{'forwardEps':2},'solidite':{'totalDebt':100,'totalCash':50,'ebitda':100,'freeCashflow':100}}}
        m=daily_metrics(r,20,'2026-12-04');self.assertEqual(m['per_previsionnel'],10);self.assertEqual(m['ev_ebitda'],20.5);self.assertEqual(m['fcf_yield_pct'],5)
    def test_missing(self):self.assertIsNone(daily_metrics(None,20,'2026-12-04')['per_previsionnel'])
    def test_currency(self):
        r={'donnees':{'identite':{'currency':'EUR','financialCurrency':'USD'},'valorisation':{'forwardEps':2}}};self.assertIsNone(daily_metrics(r,20,'2026-12-04')['per_previsionnel'])
