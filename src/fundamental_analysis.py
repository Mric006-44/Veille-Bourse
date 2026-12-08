"""Dated prospective observations, no reconstructed historical multiples."""
import json, statistics
from datetime import datetime,timezone
from v103_support import daily_metrics,num

def build(D,session,tech,fund,annual,previous):
    rows={}; old=previous.get('observations',{}); history={k:list(v) for k,v in old.items()}
    for t,f in fund.items():
        if t not in tech or tech[t].get('date_seance')!=session:continue
        d=f['donnees'];i=d['identite'];s=d['solidite'];a=annual.get(t,{});m=daily_metrics(f,tech[t]['close'],session)
        debt,cash,ebitda=map(num,(s.get('totalDebt'),s.get('totalCash'),s.get('ebitda')))
        eps=num(d['valorisation'].get('forwardEps')); prior=history.get(t,[]);last=next((x for x in reversed(prior) if x['fundamental_date']!=f.get('date_collecte_utc')),None)
        obs={'session':session,'fundamental_date':f.get('date_collecte_utc'),'forward_eps':eps,'per':m['per_previsionnel'],'ev_ebitda':m['ev_ebitda'],'fcf_yield_pct':m['fcf_yield_pct']}
        if not prior or prior[-1]['session']!=session:history.setdefault(t,[]).append(obs)
        h=a.get('historiques',[]); e0=num(h[0].get('ebitda')) if h else None; e1=num(h[1].get('ebitda')) if len(h)>1 else None
        rows[t]={**m,'ebitda_growth_pct':100*(e0/e1-1) if e0 is not None and e1 is not None and e1>0 else None,'sector':i.get('sector'),'annual_period':a.get('date_dernier_exercice'),'roic_pct':a.get('roic_pct'),'revenue_cagr_3y_pct':a.get('croissance_ca_cagr_3ans_pct'),'net_debt_ebitda':(debt-cash)/ebitda if None not in (debt,cash,ebitda) and ebitda>0 and i.get('sector') not in ('Financial Services','Financials') and m['devises_eur_confirmees'] else None,'growth':d['croissance'],'profitability':d['rentabilite'],'annual_history':a.get('historiques',[]),'forward_eps_change_pct':100*(eps/last['forward_eps']-1) if last and eps is not None and last['forward_eps'] is not None and last['forward_eps']>0 else None,'consensus_horizon_verified':False,'officially_verified':False}
    for t,row in rows.items():
        peers=[x for k,x in rows.items() if k!=t and x['sector']==row['sector'] and row['sector']]
        row['sector_medians']={}
        for k in ('per_previsionnel','ev_ebitda','fcf_yield_pct','roic_pct'):
            vals=[x[k] for x in peers if x[k] is not None];row['sector_medians'][k]={'n':len(vals),'median':statistics.median(vals) if len(vals)>=3 else None}
    return {'session':session,'rows':rows,'observations':history,'limitations':['Yahoo non certifie; variation BPA forward peut inclure changement horizon','Historique prospectif uniquement; pas de multiples historiques reconstitues']}

def calendar(D,session):
    c=json.loads((D/'catalysts.json').read_text()); f=json.loads((D/'fundamentals.json').read_text()); estimates={}
    for t,row in f['fiches'].items():
        d=row['donnees']['estimations']; dates={}
        for k in ('earningsTimestamp','earningsTimestampStart','earningsTimestampEnd'):
            v=num(d.get(k))
            if v is not None:
                try:dates[k]=datetime.fromtimestamp(v,timezone.utc).isoformat()
                except (ValueError,OverflowError,OSError):pass
        if dates:estimates[t]={'dates':dates,'collected_utc':row.get('date_collecte_utc'),'verified':False}
    return {'session':session,'events':c['catalyseurs'],'yahoo_estimates':estimates,'source':'Catalyseurs manuels et estimations Yahoo si disponibles','limitations':['Dates Yahoo non confirmees; dirigeants et positions vendeuses non implementes']}
