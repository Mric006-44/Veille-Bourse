import argparse, subprocess, sys
from pathlib import Path
MODES={'base':'backtest.py','portfolio':'portfolio_backtest.py','robustness':'robustness.py','strategies':'strategy_backtest.py','tactical':'tactical_backtest.py'}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--mode',choices=['all',*MODES],default='all');a=p.parse_args()
    for name in (MODES.values() if a.mode=='all' else [MODES[a.mode]]):
        subprocess.run([sys.executable,str(Path(__file__).with_name(name))],check=True)
