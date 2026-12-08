"""V8.4: persistent incremental Yahoo OHLCV cache, single 5-year source.
No independent market-data validation, and no buy decisions.
"""
from __future__ import annotations
import json
import logging
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / 'config' / 'market_cache.json'
CACHE = ROOT / 'data' / 'historique'
COLS = ['Open', 'High', 'Low', 'Close', 'Volume', 'Adj Close']
LOG = logging.getLogger('cache_v84')


def normalize(df):
    if isinstance(df.columns, pd.MultiIndex):
        df = df.copy()
        df.columns = df.columns.get_level_values(0)
    if df.empty:
        raise ValueError('HISTORIQUE_VIDE')
    if any(col not in df.columns for col in COLS):
        raise ValueError('COLONNES_MANQUANTES')
    df = df[COLS].copy()
    index = pd.to_datetime(df.index)
    # Preserve exchange-local session dates; UTC conversion shifts Paris midnight.
    if index.tz is not None:
        index = index.tz_localize(None)
    df.index = index.normalize()
    if df.index.has_duplicates:
        raise ValueError('DATES_DUPLIQUEES_SOURCE')
    df = df.sort_index()
    if df[COLS].isna().any().any():
        raise ValueError('VALEUR_MANQUANTE')
    if (df[['Open','High','Low','Close','Adj Close']] <= 0).any().any():
        raise ValueError('COURS_NON_POSITIF')
    if (df['Volume'] < 0).any():
        raise ValueError('VOLUME_NEGATIF')
    return df


"""Closed-session policy; never fabricate or forward-fill OHLCV."""
from datetime import timedelta
import pandas as pd
import exchange_calendars as xc

def expected_session(now):
    now=pd.Timestamp(now)
    if now.tzinfo is None: raise ValueError('Timezone required')
    cal=xc.get_calendar('XPAR')
    day=now.tz_convert('Europe/Paris').date()
    sessions=cal.sessions_in_range(str(day-timedelta(days=20)),str(day))
    eligible=[s for s in sessions if cal.session_close(s)+pd.Timedelta(minutes=20)<=now]
    if not eligible: raise ValueError('No closed session')
    return pd.Timestamp(eligible[-1]).tz_localize(None).normalize()

def closed_rows(frame, expected):
    if frame is None: raise ValueError('HISTORIQUE_VIDE')
    frame=frame.copy()
    frame.index=pd.to_datetime(frame.index).tz_localize(None).normalize()
    return frame.loc[frame.index<=expected].dropna(how='all')


class Cache:
    def __init__(self, original_download, config=None, directory=None, now=None, offline=False):
        self.original_download = original_download
        self.cfg = config if config is not None else json.loads(CONFIG.read_text(encoding='utf-8'))
        self.directory = Path(directory) if directory else CACHE
        self.now = now or datetime.now(ZoneInfo('Europe/Paris'))
        self.stats = {'full': 0, 'incremental': 0, 'fallback': 0, 'unchanged': 0, 'errors': {}}
        self._memory = {}
        self.offline = offline

    def path(self, ticker):
        if not ticker or any(x in ticker for x in ('/', '\\', '..')):
            raise ValueError('TICKER_INVALIDE')
        return self.directory / f'{ticker}.csv'

    def read(self, ticker):
        path = self.path(ticker)
        if not path.is_file():
            return None
        try:
            frame = pd.read_csv(path, index_col='Date', parse_dates=['Date'])
            return normalize(frame)
        except (ValueError, KeyError, pd.errors.ParserError) as exc:
            LOG.warning('Cache invalide pour %s: %s; reconstruction complete', ticker, exc)
            return None

    def remote(self, ticker, start=None):
        expected = expected_session(self.now)
        start = pd.Timestamp(start) if start is not None else pd.Timestamp(self.now.date())-pd.DateOffset(years=self.cfg['historique_annees'], days=7)
        import time
        for attempt in range(3):
            try:
                df = normalize(closed_rows(self.original_download(ticker,start=start.date().isoformat(),end=(expected+pd.Timedelta(days=1)).date().isoformat(),interval='1d',auto_adjust=False,progress=False,threads=False),expected))
                if df.index[-1]!=expected: raise ValueError('SEANCE_MANQUANTE')
                return df
            except TypeError: raise
            except ValueError as exc:
                if attempt==2 or str(exc) not in ('SEANCE_MANQUANTE','HISTORIQUE_VIDE','VALEUR_MANQUANTE'):raise
                time.sleep(2**attempt)
            except Exception:
                if attempt==2: raise
                time.sleep(2**attempt)

    def monthly_full(self):
        # First Saturday of each month; never force a remote fetch in offline replay.
        d = self.now.date()
        return not self.offline and d.weekday() == 5 and d.day <= 7 and self.cfg['verification_complete_mensuelle']

    def _save(self, ticker, df, old):
        self.directory.mkdir(parents=True, exist_ok=True)
        if old is not None and df.equals(old):
            self.stats['unchanged'] += 1
            return
        tmp = self.path(ticker).with_suffix('.csv.tmp')
        df.to_csv(tmp, index_label='Date', date_format='%Y-%m-%d', float_format='%.10g')
        tmp.replace(self.path(ticker))

    def get(self, ticker):
        if ticker in self._memory:
            return self._memory[ticker].copy()
        old = self.read(ticker)
        expected=expected_session(self.now)
        try:
            if old is not None and old.index[-1]>expected: raise ValueError('CACHE_SEANCE_NON_CLOTUREE')
            if old is not None and old.index[-1]==expected and len(old)>=self.cfg['minimum_seances_pour_calcul'] and not self.monthly_full():
                self.stats['unchanged']+=1
                self._memory[ticker]=old
                return old.copy()
            if self.offline:
                raise ValueError('CACHE_HORS_LIGNE_INSUFFISANT')
            if old is None or self.monthly_full():
                df = self.remote(ticker)
                self.stats['full'] += 1
            else:
                since = old.index[-1] - pd.Timedelta(days=self.cfg['chevauchement_jours'])
                new = self.remote(ticker, since)
                shared = old.index.intersection(new.index)
                # Changes of the adjustment factor may affect the entire history.
                changed_factor = False
                if len(shared):
                    a = (old.loc[shared, 'Adj Close'] / old.loc[shared, 'Close']).astype(float)
                    b = (new.loc[shared, 'Adj Close'] / new.loc[shared, 'Close']).astype(float)
                    changed_factor = bool(((a - b).abs() > self.cfg['tolerance_facteur_ajustement']).any())
                if changed_factor:
                    LOG.info('Adjusted-price factor changed for %s; fetching full 5y', ticker)
                    df = self.remote(ticker)
                    self.stats['fallback'] += 1
                else:
                    df = pd.concat([old.loc[~old.index.isin(new.index)], new]).sort_index()
                    self.stats['incremental'] += 1
            floor = pd.Timestamp(self.now.date()) - pd.DateOffset(years=self.cfg['historique_annees'])
            df = normalize(df.loc[df.index >= floor])
            if len(df) < self.cfg['minimum_seances_pour_calcul']:
                raise ValueError('HISTORIQUE_TROP_COURT')
            self._save(ticker, df, old)
        except Exception as exc:
            self.stats['errors'][ticker] = str(exc)[:200]
            # Fail closed: no stale source silently represented as refreshed.
            raise
        self._memory[ticker] = df
        return df.copy()

    def download(self, ticker, *args, **kwargs):
        # Compatible adapter for existing yf.download(ticker, period='2y'|'5y', ...).
        if not isinstance(ticker, str):
            raise TypeError('Téléchargement groupé non pris en charge par cet adaptateur')
        return self.get(ticker)

    def save_stats(self):
        out = ROOT / 'data' / 'market_cache_stats.json'
        out.write_text(json.dumps({'version':'8.4','updated_at':self.now.isoformat(),**self.stats},indent=2,ensure_ascii=False),encoding='utf-8')
