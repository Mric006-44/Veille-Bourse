"""Explicit decision import and local private transaction journal. No broker access."""
import json, hashlib, math, argparse, os
from pathlib import Path
from datetime import datetime, timezone, date
from forward_test import stamp

def import_decisions(D,state,session,r,tax):
    p=state['portfolios']['chatgpt'];seen=set(state.get('decision_ids',[]))
    for f in sorted((D/'decisions').glob('*.json')):
        c=json.loads(f.read_text());key=hashlib.sha256(json.dumps(c,sort_keys=True).encode()).hexdigest()
        if key in seen:continue
        seen.add(key)
        if c.get('decision')!='ACHAT_CONFIRME':continue
        required=('ticker','sector','isin','price','stop','target','recorded_utc','session','evidence','pea_verified','ttf_verified','tax','liquidity','review_date')
        if any(k not in c for k in required):raise ValueError('Incomplete decision '+f.name)
        if not c['evidence'] or c['pea_verified'] is not True or c['ttf_verified'] is not True or not c['isin'].startswith('FR') or not c['ticker'].endswith('.PA') or not c['sector']:raise ValueError('Unverified decision')
        if c['session']!=session or stamp(c['recorded_utc']).date()<date.fromisoformat(session) or stamp(c['recorded_utc'])>datetime.now(timezone.utc):raise ValueError('Stale/future decision')
        if date.fromisoformat(c['review_date'])<date.fromisoformat(session):raise ValueError('Review date invalid')
        if not all(isinstance(c[k],(int,float)) and math.isfinite(c[k]) for k in ('price','stop','target','tax','liquidity')):raise ValueError('Invalid numbers')
        if not 0<c['stop']<c['price']<c['target'] or (c['target']-c['price'])/(c['price']-c['stop'])<2 or c['liquidity']<r['liquidite_min_eur'] or tax['annee']!=date.fromisoformat(session).year or c['tax'] not in (0,tax['taux_pct']/100):raise ValueError('Risk or tax invalid')
        p['pending'].append({**c,'signal_id':key})
    state['decision_ids']=sorted(seen)

def append_real(path,event):
    if event.get('confirmed') is not True or not event.get('evidence'):raise ValueError('Explicit confirmation required')
    if event.get('side') not in ('BUY','SELL') or type(event.get('qty')) is not int or event['qty']<=0:raise ValueError('Invalid transaction')
    for k in ('price','fee','tax'):
        if not isinstance(event.get(k),(float,int)) or not math.isfinite(event[k]) or event[k]<0:raise ValueError('Invalid '+k)
    if event['price']<=0 or not event.get('isin') or not event.get('ticker'):raise ValueError('Identity or price missing')
    stamp(event['executed_utc']);path=Path(path).expanduser().resolve()
    if Path(__file__).resolve().parents[1] in path.parents:raise ValueError('Private journal must be outside repository')
    rows=json.loads(path.read_text()) if path.exists() else []
    if any(x['id']==event['id'] for x in rows):raise ValueError('Duplicate transaction')
    held=sum(x['qty']*(1 if x['side']=='BUY' else -1) for x in rows if x['isin']==event['isin'])
    if event['side']=='SELL' and event['qty']>held:raise ValueError('Insufficient recorded holdings')
    rows.append(event);path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(rows,indent=2));os.chmod(tmp,0o600);tmp.replace(path)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('journal');p.add_argument('event');a=p.parse_args();append_real(a.journal,json.loads(Path(a.event).read_text()))
