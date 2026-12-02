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

def install(module):
    original=module.normalize
    def normalize(df):
        try: return original(df)
        except ValueError as exc:
            if 'VALEUR_MANQUANTE' in str(exc):
                bad=df.isna(); details=[(str(i),[str(c) for c in bad.columns[bad.loc[i].to_numpy()]]) for i in bad.index[bad.any(axis=1)][:5]]
                raise ValueError(f'VALEUR_MANQUANTE {details}') from exc
            raise
    module.normalize=normalize
    original_get=module.Cache.get
    def remote(self,ticker,start=None):
        expected=expected_session(self.now)
        start=pd.Timestamp(start) if start is not None else pd.Timestamp(self.now.date())-pd.DateOffset(years=self.cfg['historique_annees'],days=7)
        opts=dict(start=start.date().isoformat(),end=(expected+pd.Timedelta(days=1)).date().isoformat(),interval='1d',auto_adjust=False,progress=False,threads=False)
        import time
        for attempt in range(3):
            try:
                df=normalize(closed_rows(self.original_download(ticker,**opts),expected))
                if df.index[-1]!=expected: raise ValueError(f'SEANCE_MANQUANTE {expected.date()}')
                return df
            except (ValueError,TypeError): raise
            except Exception:
                if attempt==2: raise
                time.sleep(2**attempt)
    def get(self,ticker):
        expected=expected_session(self.now)
        old=self.read(ticker)
        if old is not None and old.index[-1]==expected and len(old)>=self.cfg['minimum_seances_pour_calcul'] and not self.monthly_full():
            if ticker not in self._memory: self.stats['unchanged']+=1
            self._memory[ticker]=old
            return old.copy()
        # Reject any cache with an unfinished session before merging.
        if old is not None and old.index[-1]>expected:
            raise ValueError(f'CACHE_CONTIENT_SEANCE_NON_CLOTUREE {ticker}')
        df=original_get(self,ticker)
        if df.index[-1]!=expected: raise ValueError(f'SEANCE_MANQUANTE {ticker}')
        return df
    module.Cache.remote=remote
    module.Cache.get=get
