"""Prospective daily OHLC simulation. Never executes orders. State is append-only by session."""
import json, math, copy
from datetime import datetime, timezone, date
from pathlib import Path
import pandas as pd
import exchange_calendars as xc
from v103_support import load, num
from risk import plan
NAMES=('croissance_momentum','value_rebond','cassure','chatgpt')

def stamp(s):
    t=datetime.fromisoformat(s.replace('Z','+00:00'))
    if t.tzinfo is None: raise ValueError('Timezone required')
    return t

def new_state(session):
    return {'start_session':session,'last_session':None,'portfolios':{k:{'cash':2000.,'positions':{},'trades':[],'equity':[],'pending':[],'rejections':[]} for k in NAMES}}

def sizing(p, entry, stop, target, tax, r):
    fee=r['frais_pct_par_ordre']/100; slip=r['slippage_pct_par_cote']/100
    cost=entry*(1+fee+tax); risk=cost-stop*(1-slip)*(1-fee)
    used=sum(x['risk'] for x in p['positions'].values()); invested=sum(x['cost'] for x in p['positions'].values())
    if not 0<stop<entry<target or (target-entry)/(entry-stop)<2 or risk<=0:return 0
    return max(0,math.floor(min((min(r['risque_par_position_eur'],r['risque_cumule_eur']-used))/risk,min(p['cash'],r['capital_eur']-invested)/cost)))

def bar_at(frames,ticker,session):
    f=frames.get(ticker)
    if f is None or pd.Timestamp(session) not in f.index:return None
    x=f.loc[pd.Timestamp(session)]
    if isinstance(x,pd.DataFrame):return None
    b={k:num(x.get(k)) for k in ('Open','High','Low','Close','Volume','Adj Close')}
    if any(b[k] is None or b[k]<=0 for k in b if k!='Volume') or b['Volume'] is None or b['Volume']<0 or (ticker!='^FCHI' and b['Volume']==0):return None
    if not b['Low']<=min(b['Open'],b['Close'])<=max(b['Open'],b['Close'])<=b['High']:return None
    return b

def step(state,session,frames,r):
    if state['last_session'] and session<=state['last_session']:return
    bmark=bar_at(frames,'^FCHI',session)
    if bmark:
        base=state.setdefault('benchmark_base',bmark['Close']);state.setdefault('benchmark',[]).append({'session':session,'value':2000*bmark['Close']/base})
    fee=r['frais_pct_par_ordre']/100; slip=r['slippage_pct_par_cote']/100
    cal=xc.get_calendar('XPAR'); opening=cal.session_open(pd.Timestamp(session)).to_pydatetime()
    for p in state['portfolios'].values():
        def sell(t,x,raw,reason):
            fill=raw*(1-slip); gross=x['qty']*fill; net=gross*(1-fee);p['cash']+=net
            p['trades'].append({'side':'SELL','ticker':t,'session':session,'qty':x['qty'],'price':fill,'fee':gross*fee,'tax':0,'reason':reason,'pnl':net-x['cost'],'signal_id':x['signal_id']});del p['positions'][t]
        # Opening exits only; no use of intraday proceeds to fund opening purchases.
        for t,x in list(p['positions'].items()):
            b=bar_at(frames,t,session)
            if not b:raise ValueError('Missing bar for open position '+t+' '+session)
            if abs(b['Open']/x['last_close']-1)>.30 or abs((b['Adj Close']/b['Close'])/x['factor']-1)>.005:raise ValueError('Corporate action review required '+t)
            if b['Open']<=x['stop']:sell(t,x,b['Open'],'GAP_STOP')
            elif b['Open']>=x['target']:sell(t,x,b['Open'],'GAP_TARGET')
        pending=p['pending'];p['pending']=[]
        for c in pending:
            if stamp(c['recorded_utc'])>=opening or c['session']>=session:p['pending'].append(c);continue
            t=c['ticker'];b=bar_at(frames,t,session); reason=None
            if session[:4]!=c['session'][:4]:reason='TAX_YEAR_CHANGED'
            elif not b:reason='MISSING_BAR'
            elif t in p['positions'] or len(p['positions'])>=r['positions_max']:reason='POSITION_LIMIT'
            elif sum(x['sector']==c['sector'] for x in p['positions'].values())>=r['positions_par_secteur_max']:reason='SECTOR_LIMIT'
            elif abs(b['Open']/c['price']-1)>.30:reason='GAP_REVIEW'
            else:
                entry=b['Open']*(1+slip); q=sizing(p,entry,c['stop'],c['target'],c['tax'],r)
                if entry>c['price'] or b['Open']<=c['stop']:q=0 # limit at signal price; no chasing
                if q:
                    gross=q*entry;cost=gross*(1+fee+c['tax']);risk=cost-q*c['stop']*(1-slip)*(1-fee)
                    p['cash']-=cost;p['positions'][t]={**c,'qty':q,'entry':entry,'entry_session':session,'cost':cost,'risk':risk,'last_close':b['Close'],'factor':b['Adj Close']/b['Close'],'age':0}
                    p['trades'].append({'side':'BUY','ticker':t,'session':session,'qty':q,'price':entry,'fee':gross*fee,'tax':gross*c['tax'],'signal_id':c['signal_id']})
                else:reason='ENTRY_OR_RISK_LIMIT'
            if reason:p['rejections'].append({'ticker':t,'session':session,'reason':reason,'signal_id':c['signal_id']})
        for t,x in list(p['positions'].items()):
            b=bar_at(frames,t,session);x['age']+=1
            if b['Low']<=x['stop']:sell(t,x,x['stop'],'STOP')
            elif b['High']>=x['target']:sell(t,x,x['target'],'TARGET')
            elif (x.get('review_date') and session>=x['review_date']) or x['age']>=r['simulation']['max_conservation_seances'] or pd.Timestamp(session)>=pd.Timestamp(x['entry_session'])+pd.DateOffset(months=6):sell(t,x,b['Close'],'EXPIRY')
            else:x['last_close']=b['Close'];x['factor']=b['Adj Close']/b['Close']
        equity=p['cash']+sum(x['qty']*x['last_close']*(1-fee-slip) for x in p['positions'].values());p['equity'].append({'session':session,'value':equity})
    state['last_session']=session

def candidates(payload,tech,originals,fund,r,tax,session,recorded,signal_id):
    from v103_support import risk_config
    result={k:[] for k in NAMES}; originals={x['ticker']:x for x in originals}
    for k in NAMES[:-1]:
        for row in payload['top_5_par_strategie'][k]['conformes'][:5]:
            t=row['ticker']; x=tech.get(t,{}); ident=fund.get(t,{}).get('donnees',{}).get('identite',{});old=originals.get(t,{})
            if ident.get('country')!='France' or ident.get('currency')!='EUR' or not t.endswith('.PA') or not ident.get('sector') or x.get('anomalies') or (x.get('valeur_echangee_moyenne20_eur_estimee') or 0)<r['liquidite_min_eur']:continue
            if tax.get('annee')!=date.fromisoformat(session).year:continue
            d=plan(t,x,old,row,{},risk_config(),tax,today=date.fromisoformat(session));a=d['plan_exploratoire']
            if not a:continue
            price,stop,target=(a[z] for z in ('prix_signal_non_executable','stop_technique_candidat','objectif_premiere_resistance'))
            if not 0<stop<price<target or (target-price)/(price-stop)<2:continue
            # Unknown tax: conservative full rate; no legal PEA confirmation claimed.
            result[k].append({'ticker':t,'sector':ident['sector'],'price':price,'stop':stop,'target':target,'tax':0 if t in tax['non'] else tax['taux_pct']/100,'session':session,'recorded_utc':recorded,'signal_id':signal_id,'eligibility':'FRANCE_EUR_PROXY_NON_VERIFIE_PEA'})
    return result

def report(state):
    out={}
    for k,p in state['portfolios'].items():
        pnl=[x['pnl'] for x in p['trades'] if x['side']=='SELL']; vals=[2000]+[x['value'] for x in p['equity']];peak=2000;dd=0
        for v in vals:peak=max(peak,v);dd=max(dd,1-v/peak)
        losses=-sum(x for x in pnl if x<0)
        out[k]={'cash':p['cash'],'equity':vals[-1],'return_pct':(vals[-1]/2000-1)*100,'drawdown_pct':dd*100,'closed_trades':len(pnl),'win_rate_pct':100*sum(x>0 for x in pnl)/len(pnl) if pnl else None,'profit_factor':sum(x for x in pnl if x>0)/losses if losses else None,'fees':sum(x['fee'] for x in p['trades']),'taxes':sum(x['tax'] for x in p['trades']),'positions':p['positions'],'transactions':p['trades'],'pending':p['pending'],'rejections':p['rejections'],'equity_history':p['equity']}
    return {'session':state['last_session'],'start_session':state['start_session'],'simulation_only':True,'benchmark_cac40_price_only':state.get('benchmark',[]),'benchmark_cash':2000,'portfolios':out,'limitations':['OHLC journalier, dividendes non credites; operations sur titres suspendent la simulation','PEA non certifie pour portefeuilles algorithmiques','ChatGPT uniquement decisions explicites documentees']}

def run(D,session,payload,tech,originals,fund,signal_id,recorded):
    path=D/'forward_state.json';state=json.loads(path.read_text()) if path.exists() else new_state(session)
    r=load('tactical_rules.json');tax=load('transaction_tax.json');frames={}
    for f in (D/'historique').glob('*.csv'):
        frames[f.stem]=pd.read_csv(f,index_col='Date',parse_dates=True)
    cal=xc.get_calendar('XPAR');start=state['last_session'] or session
    for s in cal.sessions_in_range(start,session):step(state,str(s.date()),frames,r)
    # Freeze first candidate set per session; reruns cannot replace a prior decision.
    if state.get('last_signal_session')!=session:
        cs=candidates(payload,tech,originals,fund,r,tax,session,recorded,signal_id)
        for k in NAMES[:-1]:state['portfolios'][k]['pending'].extend(cs[k])
        state['last_signal_session']=session
    from transaction_registry import import_decisions
    import_decisions(D,state,session,r,tax)
    return state,report(state)
