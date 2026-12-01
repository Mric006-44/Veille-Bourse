"""Separate ETF data before legacy analytical reports; restore after pipeline."""
import json
from pathlib import Path
from datetime import datetime,timezone
D=Path('data');p=D/'indicateurs.json';j=json.loads(p.read_text());cfg=json.loads(Path('config/watchlist.json').read_text());names=cfg['noms_entreprises'];etfs=set(cfg['etf']);all_data=j['indicateurs'];held={}
for t in ['TTE.PA',*cfg['etf']]:
 v=all_data.get(t);held[t]={'nom':names.get(t,t),'statut':'DISPONIBLE' if v else 'INDISPONIBLE','indicateurs':v,'erreur':j.get('erreurs',{}).get(t)}
(D/'rapport_patrimonial.json').write_text(json.dumps({'schema_version':'9.2','genere_utc':datetime.now(timezone.utc).isoformat(),'source_v4':j['mise_a_jour_utc'],'instruments':held,'achats_autorises':0},ensure_ascii=False,indent=2))
backup=D/'indicateurs_v92_complets.tmp';backup.write_text(p.read_text());j['indicateurs']={t:v for t,v in all_data.items() if t not in etfs};j['nombre_reussi']=len(j['indicateurs']);j['nombre_configure']-=len(etfs)
for k in ('statuts','erreurs'):
 j[k]={t:v for t,v in j.get(k,{}).items() if t not in etfs}
p.write_text(json.dumps(j,ensure_ascii=False,indent=2))
