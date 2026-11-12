"""Current full local reproduction. Invoke through shared workload admission only.
No acquisition, network provider, publishing, real bank operation or sibling writes.
"""
import argparse,hashlib,json,subprocess,sys
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--browser',action='store_true');a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False)
root=Path(__file__).resolve().parents[1];commands=[]
steps=[('suite',[sys.executable,'-W','error::ResourceWarning','-m','unittest','discover','-s','tests/acceptance','-v']),
 ('controller',[sys.executable,'-m','unittest','discover','-s','tests/loop','-v']),
 ('contract-migration',[sys.executable,'-m','unittest','discover','-s','tests','-p','test_council_migration.py','-v']),
 ('geo',[sys.executable,'scripts/verify_s1.py','--manifest','corpora/local/geo-web-excerpts/manifest.json','--out',str(a.out/'geo')]),
 ('terms',[sys.executable,'scripts/verify_s2.py','--real-manifest','corpora/local/geo-web-excerpts/manifest.json','--out',str(a.out/'terms')]),
 ('accounting',[sys.executable,'scripts/verify_s3.py','--root','corpora/local/metrics-pinned','--out',str(a.out/'accounting')]),
 ('published',[sys.executable,'scripts/verify_published.py','--out',str(a.out/'published')]),
 ('numeric-component',[sys.executable,'scripts/verify_benchmark.py','--out',str(a.out/'numeric-component')]),
 ('synthetic-impact',[sys.executable,'scripts/verify_dependencies.py','--out',str(a.out/'synthetic-impact')]),
 ('inventory',[sys.executable,'scripts/demo_inventory.py','--out',str(a.out/'inventory')]),
 ('memo',[sys.executable,'scripts/demo_memo.py','--out',str(a.out/'memo')]),
 ('runtime-export',None),
 ('runtime-verify',[sys.executable,'-m','credit_monitor.runtime_contract','verify','--packet',str(a.out/'runtime-passive.json')])]
if a.browser:steps.append(('browser',['node','scripts/verify_ui.cjs',str(a.out/'browser')]))
for name,argv in steps:
    if name=='runtime-export':
        memo=json.loads((a.out/'memo/memo-view.json').read_text())
        argv=[sys.executable,'-m','credit_monitor.runtime_contract','export','--store',str(a.out/'memo/store'),'--memo',memo['memo_id'],'--out',str(a.out/'runtime-passive.json')]
    result=subprocess.run(argv,cwd=root,capture_output=True,text=True);log=a.out/(name+'.log');log.write_text(result.stdout+result.stderr)
    commands.append({'name':name,'command':argv,'exit_code':result.returncode,'log':str(log),'log_sha256':hashlib.sha256(log.read_bytes()).hexdigest()});(a.out/'commands.json').write_text(json.dumps(commands,indent=2)+'\n')
    if result.returncode:print(json.dumps({'status':'failed','step':name,'log':str(log)}));raise SystemExit(result.returncode)
(a.out/'summary.json').write_text(json.dumps({'status':'engineering_checks_passed','browser_exercised':a.browser,'human_validation':'pending','real_model':'not_evaluated','operative_validity':'pending','independent_importance':'pending','human_study':'not_evaluated','sealed_cohort':'developer_evaluated_only','runtime':'credit_owned_stub_only'},indent=2)+'\n')
print(a.out/'summary.json')
