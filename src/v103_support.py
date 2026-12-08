"""V10.3: configuration, provenance and conservative daily valuation."""
import json, math, hashlib, subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
VERSION='10.4.0'
def load(name): return json.loads((ROOT/'config'/name).read_text(encoding='utf-8'))
MAP={'initial_capital_eur':'capital_eur','max_risk_per_position_eur':'risque_par_position_eur','max_open_risk_eur':'risque_cumule_eur','fee_pct_per_side':'frais_pct_par_ordre','slippage_pct_per_side':'slippage_pct_par_cote','stop_atr_multiple':'stop_atr_min_multiple','min_turnover_eur':'liquidite_min_eur','max_positions':'positions_max'}
def portfolio_config():
    p=load('portfolio.json'); r=load('tactical_rules.json')
    return {**p,**{k:r[v] for k,v in MAP.items()}}
def base_backtest_config():
    p=load('backtest.json');r=load('tactical_rules.json')
    return {**p,'min_turnover_eur':r['liquidite_min_eur'],'fee_pct':r['frais_pct_par_ordre'],
            'max_risk_eur':r['risque_par_position_eur'],'stop_atr_multiple':r['stop_atr_min_multiple']}
def risk_config():
    p=load('risk_rules.json'); r=load('tactical_rules.json')
    return {**p,**{k:r[k] for k in p.keys() & r.keys() if k!='version'}}
def validate():
    r=load('tactical_rules.json')
    expected={'capital_eur':2000,'risque_par_position_eur':20,'risque_cumule_eur':60,'positions_max':3,'positions_par_secteur_max':2,'liquidite_min_eur':1000000,'frais_pct_par_ordre':.35}
    for k,v in expected.items():
        if r.get(k)!=v: raise ValueError('REGLE_TACTIQUE_NON_CONFORME '+k)
    w=load('watchlist.json'); allowed=set(w.get('cac40_indicatif',[])+w.get('actions_supplementaires',[])+w.get('etf',[]))
    if not isinstance(w.get('patrimonial'),list) or not set(w['patrimonial'])<=allowed: raise ValueError('WATCHLIST_PATRIMONIALE_INVALIDE')
    # Legacy scoring guards remain intentional; do not silently override them.
    return r,w
def provenance():
    try: sha=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    except (OSError,subprocess.CalledProcessError): sha=None
    files=list((ROOT/'config').glob('*.json'))+[ROOT/'data'/n for n in ('fundamentals.json','annual_accounts.json')]
    return {'code_commit':sha,'sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(files) if p.is_file()}}
def num(x):
    try: v=float(x); return v if math.isfinite(v) else None
    except (TypeError,ValueError): return None
def daily_metrics(record, close, session):
    d=(record or {}).get('donnees',{}); i=d.get('identite',{}); v=d.get('valorisation',{}); s=d.get('solidite',{}); a=d.get('actionnaire',{})
    price=num(close); shares=num(i.get('sharesOutstanding')); same=i.get('currency')=='EUR' and i.get('financialCurrency')=='EUR'; cap=price*shares if same and price and price>0 and shares and shares>0 else None
    def div(x,y): return x/y if x is not None and y is not None and y>0 else None
    eps=num(v.get('forwardEps')); trailing=num(v.get('trailingEps')); debt=num(s.get('totalDebt')); cash=num(s.get('totalCash')); ebitda=num(s.get('ebitda')); fcf=num(s.get('freeCashflow')); dividend=num(a.get('dividendRate'))
    financial=i.get('sector') in ('Financial Services','Financials'); ev=cap+debt-cash if not financial and cap is not None and debt is not None and cash is not None else None
    return {'session':session,'date_collecte_utc':(record or {}).get('date_collecte_utc'),'source':'Estimation cours du jour et fondamentaux Yahoo en cache','capitalisation':cap,'per_previsionnel':div(price,eps) if same and price is not None and price>0 else None,'per_ttm':div(price,trailing) if same and price is not None and price>0 else None,'ev_ebitda':div(ev,ebitda) if ev is not None and ev>0 else None,'fcf_yield_pct':100*div(fcf,cap) if not financial and div(fcf,cap) is not None else None,'rendement_dividende_pct':100*div(dividend,price) if same and dividend is not None and dividend>=0 and div(dividend,price) is not None else None,'devises_eur_confirmees':same}
