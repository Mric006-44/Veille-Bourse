"""Append-only, content-addressed snapshots; no simulated or real execution."""
import json, hashlib, os
from pathlib import Path
from datetime import datetime, timezone

def canonical(x):
    return json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False)

def archive(directory, session, payload, kind='ALGORITHMIC', now=None):
    if kind not in ('ALGORITHMIC','CHATGPT_CONFIRMED','REAL_EXECUTION'): raise ValueError('Unknown kind')
    if kind!='ALGORITHMIC' and not payload.get('explicit_evidence'): raise ValueError('Explicit evidence required')
    body={'model_version':'10.0.0','session':session,'kind':kind,'payload':payload}
    key=hashlib.sha256(canonical(body).encode()).hexdigest()
    directory=Path(directory)/session[:7];directory.mkdir(parents=True,exist_ok=True)
    path=directory/(key+'.json')
    if path.exists(): return key
    record={**body,'id':key,'recorded_utc':now or datetime.now(timezone.utc).isoformat()}
    tmp=path.with_suffix('.tmp');tmp.write_text(canonical(record)+'\n');os.replace(tmp,path)
    return key
