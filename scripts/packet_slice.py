"""Freeze sources/evidence into a report; controller separately validates and accepts it."""
import argparse,hashlib,json,platform,sqlite3,sys,tarfile
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--details',type=Path,required=True);a=p.parse_args()
details=json.loads(a.details.read_text());out=a.out;out.mkdir(parents=True,exist_ok=True)
files=sorted(p for p in Path('.').rglob('*') if p.is_file() and not any(x in p.parts for x in ['artifacts','corpora','.build-loop','__pycache__','.git','.venv']))
manifest={'python':sys.version,'sqlite':sqlite3.sqlite_version,'platform':platform.platform(),'git_commit':None,'files':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}}
(out/'source-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
with tarfile.open(out/'source-snapshot.tar.gz','w:gz') as archive:
 for p in files:archive.add(p,arcname=str(p))
report={**details,'human_validation':'pending','source_snapshot':str(out/'source-snapshot.tar.gz')}
report['artifacts']={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in out.rglob('*') if p.is_file() and p.name!='report.json' and not any(x in p.parts for x in ['store','real-store','synthetic-store','fixture-authoring-store']) and p.stat().st_size}
(out/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(out/'report.json')
