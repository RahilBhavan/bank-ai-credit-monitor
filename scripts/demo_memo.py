"""Fresh local GEO source -> replay proposal -> reviewed-question memo -> offline replay."""
import argparse,json,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from credit_monitor.store import Store
from credit_monitor.memo import MemoService
from credit_monitor.memo_export import export_memo,verify_memo
p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args()
subprocess.run([sys.executable,'scripts/demo_model.py','--out',str(a.out)],check=True)
s=Store(a.out/'store');service=MemoService(s);run=json.loads((a.out/'run.json').read_text());v=service.from_run(run['run_id'],'2027-01-01T00:00:00Z','source_available')
assert v['status']=='draft' and len(v['body']['open_items'])==3
(a.out/'memo-view.json').write_text(json.dumps(v,indent=2)+'\n')
subprocess.run([sys.executable,'-m','credit_monitor','--store',str(a.out/'store'),'memo-export','--id',v['memo_id'],'--out',str(a.out/'bundle')],check=True)
subprocess.run([sys.executable,'-m','credit_monitor','memo-verify',str(a.out/'bundle')],check=True)
assert verify_memo(a.out/'bundle')['human_validation']=='pending'
print(json.dumps({'status':'passed','actual_source':'GEO developer-captured partial web excerpts','memo_status':v['status'],'unresolved':len(v['body']['open_items']),'model':'builder_authored_replay','domain_validation':'pending'}))
