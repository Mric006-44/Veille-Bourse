import unittest, copy
import pandas as pd
from forward_test import new_state,step,sizing,report
from v103_support import load
from transaction_registry import append_real
from pathlib import Path
import tempfile
class Forward(unittest.TestCase):
 def setUp(self):
  self.r=load('tactical_rules.json');self.s=new_state('2026-12-08');self.p=self.s['portfolios']['cassure'];self.c={'ticker':'AAA.PA','sector':'Tech','price':100,'stop':95,'target':115,'tax':.004,'session':'2026-12-08','recorded_utc':'2026-12-08T20:00:00+00:00','signal_id':'a'}
 def frames(self,day,op=99,lo=98,hi=101,close=100):
  return {'AAA.PA':pd.DataFrame([{'Open':op,'Low':lo,'High':hi,'Close':close,'Volume':1000,'Adj Close':close}],index=pd.to_datetime([day]))}
 def test_no_same_day(self):
  self.p['pending']=[self.c];step(self.s,'2026-12-08',self.frames('2026-12-08'),self.r);self.assertFalse(self.p['trades'])
 def test_risk_and_idempotence(self):
  self.p['pending']=[self.c];f=self.frames('2026-12-09');step(self.s,'2026-12-09',f,self.r);self.assertLessEqual(self.p['positions']['AAA.PA']['risk'],20);before=copy.deepcopy(self.s);step(self.s,'2026-12-09',f,self.r);self.assertEqual(before,self.s)
 def test_stop_first(self):
  self.p['pending']=[self.c];step(self.s,'2026-12-09',self.frames('2026-12-09',lo=94,hi=116),self.r);self.assertEqual(self.p['trades'][-1]['reason'],'STOP');self.assertLess(self.p['trades'][-1]['pnl'],0)
 def test_gap(self):
  self.p['pending']=[self.c];step(self.s,'2026-12-09',self.frames('2026-12-09'),self.r);step(self.s,'2026-12-10',self.frames('2026-12-10',op=90,lo=89,hi=94,close=92),self.r);self.assertEqual(self.p['trades'][-1]['reason'],'GAP_STOP')
 def test_late_signal(self):
  self.c['recorded_utc']='2026-12-09T10:00:00+00:00';self.p['pending']=[self.c];step(self.s,'2026-12-09',self.frames('2026-12-09'),self.r);self.assertFalse(self.p['trades'])
 def test_bad_rr(self):self.assertEqual(sizing(self.p,100,95,105,.004,self.r),0)
 def test_missing_bar(self):
  self.p['pending']=[self.c];step(self.s,'2026-12-09',self.frames('2026-12-09'),self.r)
  with self.assertRaises(ValueError):step(self.s,'2026-12-10',{},self.r)
 def test_unconfirmed_real(self):
  with tempfile.TemporaryDirectory() as d:
   with self.assertRaises(ValueError):append_real(Path(d)/'journal.json',{})
