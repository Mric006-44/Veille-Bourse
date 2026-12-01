"""Apply to a local V9.1 checkout; no network, no commit. Python 3.11."""
import argparse,json,csv,io,re
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('repo',type=Path);p.add_argument('univers',type=Path,help='CSV UTF-8 ticker;nom, composition CAC All-Tradable verifiee');a=p.parse_args();root=a.repo
changes={}
def read(n): return (root/n).read_text(encoding='utf-8')
def edit(n, pairs):
 s=read(n)
 for old,new in pairs:
  if s.count(old)!=1: raise SystemExit(f'Ancre incompatible: {n}: {old[:80]}')
  s=s.replace(old,new)
 changes[n]=s
cfg=json.loads(read('config/watchlist.json'))
rows=list(csv.DictReader(io.StringIO(a.univers.read_text(encoding='utf-8-sig')),delimiter=';'))
if not rows or set(rows[0])!={'ticker','nom'}: raise SystemExit('CSV attendu: ticker;nom')
names={}
for r in rows:
 t=r['ticker'].strip().upper();n=r['nom'].strip()
 if not re.fullmatch(r'[A-Z0-9^.=\-]{1,25}',t) or not n or t in names: raise SystemExit(f'Ligne invalide ou doublon: {r}')
 names[t]=n
if not 120<=len(names)<=498: raise SystemExit('Composition incomplete ou trop grande')
if 'TTE.PA' not in names: raise SystemExit('TTE.PA absent: verifier composition')
for t in ('GPEA.PA','WPEA.PA'):
 if t in names: raise SystemExit('ETF dans univers actions')
cfg['cac40_indicatif']=[t for t in cfg['cac40_indicatif'] if t in names];cfg['actions_supplementaires']=[t for t in names if t not in cfg['cac40_indicatif']];cfg['etf']=['GPEA.PA','WPEA.PA'];names.update({'GPEA.PA':'Amundi PEA Global MSCI ACWI','WPEA.PA':'iShares MSCI World Swap PEA'});cfg['noms_entreprises']=names;cfg['note']='CAC All-Tradable fourni par utilisateur, filtre tactique 1 M EUR / 20 seances; composition et PEA a verifier.'
changes['config/watchlist.json']=json.dumps(cfg,ensure_ascii=False,indent=2)+'\n'
edit('cache_v84.py',[("    df = df.sort_index()\n    if df[COLS].isna()", "    df = df.sort_index().dropna(how='all')\n    if df.empty:\n        raise ValueError('HISTORIQUE_VIDE')\n    if df[COLS].isna()"),("if len(df) < self.cfg['minimum_seances_pour_calcul']:","if len(df) < (1 if ticker in ('GPEA.PA','WPEA.PA') else self.cfg['minimum_seances_pour_calcul']):"),("return normalize(self.original_download(ticker, **opts))","for attempt in range(3):\n            try:\n                return normalize(self.original_download(ticker, **opts))\n            except Exception:\n                if attempt == 2: raise\n                import time\n                time.sleep(2 ** attempt)")])
edit('collecte.py',[("len(symbols) > 180","len(symbols) > 500"),("superieur a 180 titres","superieur a 500 titres"),("if len(df)<210:\n                raise", "if len(df)<210 and 'etf' not in memberships[ticker]:\n                raise"),("stats=indicators(df, benchmark)","stats=indicators(df, benchmark)\n            if 'etf' in memberships[ticker]:\n                issues=[x for x in issues if x!='HISTORIQUE_INSUFFISANT']\n                if len(df)<210: issues.append('HISTORIQUE_COURT_ETF')"),*[(f"c.iloc[-{n}]",f"(c.iloc[-{n}] if len(c)>={n} else np.nan)") for n in (6,21,61)],("sma20.iloc[-6]","(sma20.iloc[-6] if len(c)>=6 else np.nan)"),("c.rolling(50).mean().iloc[-6]","(c.rolling(50).mean().iloc[-6] if len(c)>=6 else np.nan)"),("c.rolling(200).mean().iloc[-6]","(c.rolling(200).mean().iloc[-6] if len(c)>=6 else np.nan)"),("'config/watchlist.json; CAC 40 indicatif non certifie'","'config/watchlist.json; CAC All-Tradable indicatif'")])
edit('screening.py',[("for ticker,s in sorted(v4['indicateurs'].items()):\n        reasons=[]","for ticker,s in sorted(v4['indicateurs'].items()):\n        if 'etf' in s.get('groupes',[]): continue\n        reasons=[]")])
edit('fondamentaux_v8.py',[("('cac40_indicatif','actions_supplementaires','etf')","('cac40_indicatif','actions_supplementaires')")])
# Preserve old pipeline and schemas; isolate ETFs before legacy downstream scripts.
for n in ('patrimoine_v92.py','pipeline_status_v92.py'):
 changes[n]=(Path(__file__).parent/n).read_text(encoding='utf-8')
edit('.github/workflows/collecte.yml',[("name: Veille Bourse V9.1","name: Veille Bourse V9.2"),("      - name: Rapports V7 et V7.3","      - name: Rapport patrimonial et isolation ETF\n        run: python patrimoine_v92.py\n      - name: Rapports V7 et V7.3"),("      - name: Publication\n        run: |","      - name: Restauration indicateurs complets et statut\n        if: always()\n        env:\n          JOB_STATUS: ${{ job.status }}\n        run: python pipeline_status_v92.py\n      - name: Publication\n        if: always()\n        run: |"),("          git add data/","          if [ \"${{ job.status }}\" = success ]; then git add data/; else git add data/pipeline_status.json; fi"),("Veille V9.1 - portefeuille historique catalyseurs valorisation","Veille V9.2 - collecte et patrimoine")])
# Verify all anchors and syntax before writing.
for n,s in changes.items():
 if n.endswith('.py'): compile(s,n,'exec')
for n,s in changes.items(): (root/n).write_text(s,encoding='utf-8')
print('Fichiers modifies:',*changes,sep='\n');print('Verifier git diff et executer les tests avant commit.')
