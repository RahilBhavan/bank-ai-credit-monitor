"""Actual subprocess/restart CLI proof for the local pinned SEC snapshot and negative paths."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--out',type=Path,required=True);parser.add_argument('--root',type=Path,required=True)
    args=parser.parse_args();args.out.mkdir(parents=True,exist_ok=False)
    commands=[]
    def run(*argv, expected=0):
        cmd=[sys.executable,'-m','credit_monitor','--store',str(args.out/'store'),*map(str,argv)]
        p=subprocess.run(cmd,text=True,capture_output=True)
        commands.append({'command':cmd,'exit_code':p.returncode,'stdout':p.stdout,'stderr':p.stderr})
        (args.out/'commands.json').write_text(json.dumps(commands,indent=2)+'\n')
        assert p.returncode==expected,(argv,p.returncode,p.stdout,p.stderr)
        return json.loads(p.stdout)
    drift=args.out/'drifted-snapshot';drift.mkdir()
    (drift/'LICENSE').write_text('changed compatibility input')
    denied=run('import-metrics','--root',drift,expected=2)
    assert denied['code']=='adapter_pin_mismatch'
    initial=run('import-metrics','--root',args.root)
    retry=run('import-metrics','--root',args.root)
    assert initial['batch_id']==retry['batch_id'] and retry['status']=='already_imported'
    def calc(cutoff,mode='source_available',issuer='0000320193',start='2024-09-29',kind='real_source',expected=0):
        return run('calculate-fcf','--issuer',issuer,'--start',start,'--end','2025-09-27',
                   '--as-of',cutoff,'--mode',mode,'--source-kind',kind,expected=expected)
    positive=calc('2025-11-02T00:00:00Z');assert positive['value']=='98767000000'
    before=calc('2025-10-31T22:00:00Z');assert before['status']=='uncomputed'
    unknown=calc('2025-11-02T00:00:00Z','system_known');assert unknown['status']=='uncomputed'
    known=calc(datetime.now(timezone.utc).isoformat(),'system_known');assert known['status']=='uncomputed' and known['reasons']==['as_of_after_snapshot_coverage']
    geo=calc('2025-11-02T00:00:00Z',issuer='0000923796',expected=2);assert geo['code']=='outside_reviewed_scope'
    wrongperiod=calc('2025-11-02T00:00:00Z',start='2025-01-01',expected=2);assert wrongperiod['code']=='outside_reviewed_scope'
    synthetic=calc('2025-11-02T00:00:00Z',kind='synthetic');assert synthetic['status']=='uncomputed'
    history=run('fact-history');assert len(history['facts'])>=2
    historical=run('accounting-calculation','--id',positive['calculation_id']);assert historical==positive
    # Verify retained ledger source hashes are enforced after an actual process restart.
    from hashlib import sha256
    stored=args.out/'store'/'blobs'/initial['batch_id']
    original=stored.read_bytes();stored.write_bytes(b'{}')
    tamper=calc('2025-11-02T00:00:00Z',expected=2);assert tamper['code']=='corrupt_accounting_source'
    stored.write_bytes(original);assert sha256(stored.read_bytes()).hexdigest()==initial['batch_id']
    assert calc('2025-11-02T00:00:00Z')==positive
    summary={'status':'passed','commands':len(commands),'fcf_usd':positive['value'],
             'before_source':'uncomputed','before_local_ingestion':'uncomputed','geo':'outside_reviewed_scope',
             'after_snapshot_coverage':'uncomputed','source_tamper':'detected','human_validation':'pending'}
    (args.out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary,indent=2))


if __name__=='__main__': main()
