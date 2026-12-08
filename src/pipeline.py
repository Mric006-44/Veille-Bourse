"""Independent V10 pipeline. Offline replay never archives prospective signals."""
import argparse,json,os,shutil,tempfile
from pathlib import Path
from datetime import datetime,timezone
import pandas as pd
import market_data,technical,quality,screening,daily_report,initial_risk,fundamentals,annual_accounts,fundamental_report,strategy_report,valuation,risk_policy,catalysts,reporting,signals
from v103_support import VERSION,validate,provenance
from report_integrity import build_payload
ROOT=Path(__file__).resolve().parents[1]; D=ROOT/'data'
def read(name):return json.loads((D/(name+'.json')).read_text())
def write(name,obj):
 p=D/(name+'.json');tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False));tmp.replace(p)
def run(offline=False,refresh=False,annual=False,as_of=None, *, now=None):
 if offline and not as_of:raise ValueError('Date --as-of obligatoire en mode offline')
 now=pd.Timestamp(as_of) if offline else (pd.Timestamp(now) if now is not None else pd.Timestamp.now(tz='Europe/Paris'))
 expected=market_data.expected_session(now);session=str(expected.date())
 def remote(*a,**k):
  if offline:raise ValueError('OFFLINE_NO_REMOTE')
  import yfinance as yf
  return yf.download(*a,**k)
 cache=market_data.Cache(remote,now=now,offline=offline)
 def fetch(t):
  old=cache.cfg['minimum_seances_pour_calcul'];cache.cfg['minimum_seances_pour_calcul']=1 if t in watch.get('etf',[]) else old
  try:return cache.get(t)
  finally:cache.cfg['minimum_seances_pour_calcul']=old
 backup={p.name:p.read_bytes() for p in D.glob('*.json')}
 try:
  rules,watch=validate()
  technical.main(fetch,now.date());tech=read('indicateurs');coverage=tech['nombre_reussi']/tech['nombre_configure']
  if coverage<.9 or any(x['date_seance']!=session for x in tech['indicateurs'].values()):raise ValueError('COVERAGE_OR_SESSION')
  screening.main();quality.main(fetch);daily_report.main();initial_risk.main()
  eligible={t for t,x in tech['indicateurs'].items() if x['qualite']=='A_VERIFIER' and (x.get('valeur_echangee_moyenne20_eur_estimee') or 0)>=rules['liquidite_min_eur']}| (set(watch['patrimonial'])-set(watch.get('etf',[])))
  if not offline and (refresh or not (D/'fundamentals.json').exists()):fundamentals.run(eligible=eligible)
  if not offline and (annual or not (D/'annual_accounts.json').exists()):annual_accounts.run(eligible=eligible)
  fundamental_report.main();strategy_report.main();valuation.main();risk_policy.main();catalysts.main();reporting.main()
  patr={};errors={}
  for t in watch['patrimonial']:
   try:
    if t in tech['indicateurs'] and t not in watch.get('etf',[]):patr[t]=tech['indicateurs'][t];continue
    f=fetch(t);n=len(f);c=f.Close;issues=[x for x in technical.quality(f,now.date()) if x!='HISTORIQUE_INSUFFISANT']
    if any(x in issues for x in ('VALEUR_MANQUANTE','COURS_NON_POSITIF','VOLUME_NEGATIF','OHLC_INCOHERENT','DONNEES_ANCIENNES_OU_DATE_FUTURE')):raise ValueError(str(issues))
    if n>=61:x=technical.indicators(f)
    else:
     x={'date_seance':session,'close':float(c.iloc[-1]),'seances':n,'rsi14':None,'macd_histogramme':None,'atr14':None}
     for h in (5,20,60):x[f'performance_{h}j_pct']=float(100*(c.iloc[-1]/c.iloc[-h-1]-1)) if n>h else None
     for h in (20,50,200):x[f'mm{h}']=float(c.tail(h).mean()) if n>=h else None
    patr[t]={**x,'anomalies':issues,'autorise_signal_achat':False}
   except Exception as e:errors[t]=str(e)
  payload=build_payload(read('rapport_chatgpt_tactical_rules'),read('valuation_report'),read('rapport_chatgpt_risk_rules'),session)
  write('rapport_tactique',{'schema_version':VERSION,'offline_replay':offline,**payload})
  write('rapport_patrimonial',{'schema_version':VERSION,'session':session,'offline_replay':offline,'indicateurs':patr,'erreurs':errors,'positions_non_reconfirmees':True})
  if not offline:
   import forward_test,fundamental_analysis
   recorded=datetime.now(timezone.utc).isoformat()
   sid=signals.archive(D/'signals',session,{**payload,'provenance':provenance()},now=recorded)
   fund=read('fundamentals')['fiches']; annuals=read('annual_accounts')['fiches']
   state,forward=forward_test.run(D,session,payload,tech['indicateurs'],read('strategy_report')['univers'],fund,sid,recorded)
   fa=fundamental_analysis.build(D,session,tech['indicateurs'],fund,annuals,read('fundamental_analysis') if (D/'fundamental_analysis.json').exists() else {})
   write('forward_state',state);write('forward_test',forward);write('fundamental_analysis',fa);write('financial_calendar',fundamental_analysis.calendar(D,session))
  write('status',{'version':VERSION,'status':'DEGRADED' if errors or coverage<1 else 'SUCCESS','offline_replay':offline,'session':session,'coverage':coverage,'errors':errors,'missing_tickers':tech.get('erreurs',{}),'cache':cache.stats})
 except Exception as e:
  for p in D.glob('*.json'):
   if p.name not in backup:p.unlink()
  for name,content in backup.items():(D/name).write_bytes(content)
  write('status',{'version':VERSION,'status':'FAILED','error':str(e),'session':session,'offline_replay':offline});raise
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--offline',action='store_true');p.add_argument('--refresh',action='store_true');p.add_argument('--annual',action='store_true');p.add_argument('--as-of');a=p.parse_args();run(a.offline,a.refresh,a.annual,a.as_of)
