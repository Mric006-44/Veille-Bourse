"""Stable public report interface; keep intermediate files for reproducibility."""
import json
from pathlib import Path
D=Path(__file__).resolve().parents[1]/'data'
R=D/'reports'

def read(name):
    p=D/name
    return json.loads(p.read_text(encoding='utf-8')) if p.exists() else None

def write(name,value):
    R.mkdir(exist_ok=True)
    p=R/name
    t=p.with_suffix('.tmp')
    t.write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
    t.replace(p)

def main():
    status=read('status.json')
    if not status or status.get('status') not in ('SUCCESS','DEGRADED'):
        raise ValueError('No valid pipeline status')
    for source,target in [('rapport_tactique.json','tactical.json'),('rapport_patrimonial.json','patrimonial.json')]:
        value=read(source)
        if not value or value.get('session')!=status.get('session'):
            raise ValueError('Missing or inconsistent '+source)
        write(target,value)
    write('market.json',{'session':status.get('session'),'indicators':read('indicateurs.json'),'quality':read('fiabilisation.json'),'screening':read('screening.json')})
    write('backtest.json',{'note':'Historical exploratory results; not a new backtest unless explicitly run.','base':read('backtest.json'),'portfolio':read('portefeuille_backtest.json'),'robustness':read('robustesse.json'),'strategies':read('strategy_backtest.json'),'tactical':read('tactical_backtest.json')})
    write('status.json',status)
if __name__=='__main__': main()
