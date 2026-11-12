"""Actual local source-excerpt inventory, always unvalidated importance."""
import argparse,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from credit_monitor.store import Store
from credit_monitor.inventory import InventoryService
p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False)
s=Store(a.out/'store');s.import_manifest(Path('corpora/local/geo-web-excerpts/manifest.json'))
docs=s.documents('0000923796');old=next(d for d in docs if d['role']=='predecessor');new=next(d for d in docs if d['role']=='amendment')
f=InventoryService(s).create(old['document_id'],new['document_id'],'2025-07-18T12:00:00Z','source_available');r=InventoryService(s).rank(f['inventory_id'])
(a.out/'inventory.json').write_text(json.dumps(r,indent=2)+'\n')
assert any(x['kind']=='coverage_gap' for x in r['items']) and r['metrics']['status']=='not_evaluated'
print(json.dumps({'status':'passed','items':len(r['items']),'coverage_gaps':sum(i['kind']=='coverage_gap' for i in r['items']),'importance':'not_evaluated','source':'partial web excerpts'},indent=2))
