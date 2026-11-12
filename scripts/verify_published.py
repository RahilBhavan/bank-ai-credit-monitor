"""Actual local CLI proof for exposed TELUS source transcription, not operative validity."""
import argparse
from pathlib import Path
import json
import subprocess
import sys

p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);args=p.parse_args();args.out.mkdir(parents=True,exist_ok=False)
commands=[]
def run(*argv):
 cmd=[sys.executable,'-m','credit_monitor','--store',str(args.out/'store'),*argv]
 r=subprocess.run(cmd,text=True,capture_output=True)
 commands.append({'command':cmd,'exit_code':r.returncode,'stdout':r.stdout,'stderr':r.stderr})
 (args.out/'commands.json').write_text(json.dumps(commands,indent=2)+'\n')
 assert r.returncode==0,r.stdout
 return json.loads(r.stdout)
fixture='fixtures/source-backed/telus-2024q1/manifest.json'
def calc(cut,mode):return run('published-reconstruct','--fixture',fixture,'--as-of',cut,'--mode',mode)
r=calc('2024-06-01T00:00:00Z','source_available')
assert r['status']=='reproduced' and [x['display'] for x in r['periods']]==['2.9','2.8']
assert r==calc('2024-06-01T00:00:00Z','source_available')
assert calc('2024-03-31T23:59:59Z','source_available')['status']=='unresolved'
assert calc('2024-06-01T00:00:00Z','system_known')['status']=='unresolved'
assert run('published-calculation','--id',r['calculation_id'])==r
summary={'status':'passed','commands':len(commands),'displays':[x['display'] for x in r['periods']],
         'exact_fractions':[[x['numerator'],x['denominator']] for x in r['periods']],
         'source_representation':r['source_representation'],'evidence_tier':r['evidence_tier'],
         'independent_transcription':'pending','operative_contract_review':'pending'}
(args.out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary,indent=2))
