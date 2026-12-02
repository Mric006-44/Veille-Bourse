"""V9.2 runtime adapter for the existing V9.1 repository. No local installation."""
import json, os, sys, time, subprocess
from pathlib import Path
from datetime import datetime, timezone
ROOT=Path(__file__).resolve().parent
DATA=ROOT/'data'
ETF={'GPEA.PA':'Amundi PEA Global MSCI ACWI','WPEA.PA':'iShares MSCI World Swap PEA'}
def read(p): return json.loads((ROOT/p).read_text())
def write(p,x):
 p=ROOT/p; p.parent.mkdir(parents=True,exist_ok=True); t=p.with_suffix('.tmp'); t.write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False)); t.replace(p)
def now(): return datetime.now(timezone.utc).isoformat()
def prepare():
 import re
 w=read('config/watchlist.json')
 symbols=w['cac40_indicatif']+w['actions_supplementaires']+w['etf']
 if len(symbols)!=len(set(symbols)) or not 1<=len(symbols)<=500 or any(not re.fullmatch(r'[A-Z0-9^.=\-]{1,25}',t) for t in symbols): raise ValueError('Univers statique invalide')
 if not set(ETF)<=set(w['etf']): raise ValueError('ETF manquants')
 print(f'Univers statique: {len(symbols)} titres; aucune actualisation automatique')
def collect():
 import cache_v84, collecte, screening, fiabilisation, yfinance as yf
 import pandas as pd
 from session_v921 import install, expected_session
 install(cache_v84)
 cache=cache_v84.Cache(yf.download);yf.download=cache.download
 old_universe=collecte.universe
 w=read('config/watchlist.json'); symbols=list(dict.fromkeys(w['cac40_indicatif']+w['actions_supplementaires']))
 if len(symbols)>500:raise ValueError('Univers trop grand')
 collecte.universe=lambda:(symbols,{t:[g for g in ('cac40_indicatif','actions_supplementaires') if t in w[g]] for t in symbols})
 try:
  collecte.main(); screening.main(); fiabilisation.main()
  report=read('data/indicateurs.json'); patr={}; errors={}
  expected=str(expected_session(cache.now).date())
  if any(v['date_seance']!=expected for v in report['indicateurs'].values()): raise ValueError('Seance inattendue')
  if report['nombre_reussi']<0.9*len(symbols): raise ValueError('Couverture inferieure a 90%')
  for ticker in ['TTE.PA',*ETF]:
   try:
    if ticker not in ETF: patr[ticker]=report['indicateurs'][ticker];continue
    cfg=cache.cfg.copy();cfg['minimum_seances_pour_calcul']=1
    cache.cfg=cfg
    df=cache.get(ticker); n=len(df); c=df.Close
    issues=[x for x in collecte.quality(df) if x!='HISTORIQUE_INSUFFISANT']
    if any(x in issues for x in ('VALEUR_MANQUANTE','COURS_NON_POSITIF','VOLUME_NEGATIF','OHLC_INCOHERENT','DONNEES_ANCIENNES_OU_DATE_FUTURE')):raise ValueError(str(issues))
    # Existing indicator function needs 61 observations. Short histories evaluated independently.
    if n>=61: s=collecte.indicators(df)
    else:
     s={'date_seance':str(df.index[-1].date()),'close':float(c.iloc[-1]),'seances':n}
     for h in (5,20,60):s[f'performance_{h}j_pct']=float(100*(c.iloc[-1]/c.iloc[-h-1]-1)) if n>h else None
     for h in (20,50,200):s[f'mm{h}']=float(c.tail(h).mean()) if n>=h else None
     s['rsi14']=None;s['macd_histogramme']=None;s['atr14']=None
    s.update({'groupes':['etf'],'nom':ETF[ticker],'qualite':'A_VERIFIER','anomalies':issues+(['HISTORIQUE_COURT_ETF'] if n<210 else []),'validation_independante':False,'autorise_signal_achat':False})
    patr[ticker]=s
   except Exception as e:errors[ticker]=str(e)
  write('data/rapport_patrimonial.json',{'schema_version':'9.2.1','genere_utc':now(),'indicateurs':patr,'erreurs':errors,'positions_non_reconfirmees':True})
 finally:cache.save_stats()
def filtered_fundamentals(module):
 # Preserve full configured universe on disk; temporarily filter inputs for fundamentals.
 p=ROOT/'config/watchlist.json'; original=p.read_bytes();w=json.loads(original); stats=read('data/indicateurs.json')['indicateurs']; eligible={t for t,s in stats.items() if s.get('qualite')=='A_VERIFIER' and (s.get('valeur_echangee_moyenne20_eur_estimee') or 0)>=1000000};eligible.add('TTE.PA')
 try:
  for g in ('cac40_indicatif','actions_supplementaires'):w[g]=[t for t in w[g] if t in eligible]
  w['etf']=[];write('config/watchlist.json',w);subprocess.run([sys.executable,module],check=True,cwd=ROOT)
 finally:p.write_bytes(original)
def status():
 w=read('config/watchlist.json'); result={'schema_version':'9.2.1','tentative_utc':now(),'job_status':os.getenv('JOB_STATUS','unknown'),'composition':{'mode':'statique','nombre_actions':len(w['cac40_indicatif'])+len(w['actions_supplementaires'])},'achats_autorises':0}
 try: result['cache_tentative']=read('data/cache_v84_stats.json')
 except Exception: pass
 for f in ('indicateurs','rapport_patrimonial','rapport_chatgpt_v91'):
  try:
   j=read('data/'+f+'.json'); result[f]={'date':j.get('genere_utc',j.get('mise_a_jour_utc')),'erreurs':j.get('erreurs',{}),'nombre_reussi':j.get('nombre_reussi')}
  except Exception as e:result[f]={'erreur':str(e)}
 write('data/pipeline_status.json',result)
if __name__=='__main__':
 cmd=sys.argv[1]
 if cmd=='prepare':prepare()
 elif cmd=='collect':collect()
 elif cmd=='status':status()
 elif cmd=='fundamentals':filtered_fundamentals(sys.argv[2])
 else:raise SystemExit('Commande inconnue')
