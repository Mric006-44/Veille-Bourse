import json,os
from pathlib import Path
from datetime import datetime,timezone
D=Path('data');D.mkdir(exist_ok=True);p=D/'indicateurs.json';b=D/'indicateurs_v92_complets.tmp'
if b.exists(): b.replace(p)
status=os.environ.get('JOB_STATUS','unknown');j=json.loads(p.read_text()) if p.exists() else {};dates=sorted({v['date_seance'] for v in j.get('indicateurs',{}).values() if v.get('date_seance')});out={'schema_version':'9.2','tentative_utc':datetime.now(timezone.utc).isoformat(),'statut':status,'donnees_publiees_par_ce_run':status=='success','date_source_locale':j.get('mise_a_jour_utc'),'seances_locales':dates,'erreurs_locales':j.get('erreurs',{}),'achats_autorises':0};(D/'pipeline_status.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))
