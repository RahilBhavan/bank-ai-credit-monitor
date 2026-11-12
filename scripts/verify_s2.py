#!/usr/bin/env python3
"""Observed CLI proof for synthetic terms; optional real-source gap stays unapproved."""
import argparse
from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--real-manifest',type=Path)
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=False)
    log=[]
    def cli(*arguments,real=False,expected=0):
        store=args.out/('real-store' if real else 'synthetic-store')
        command=[sys.executable,'-B','-m','credit_monitor','--store',str(store),*arguments]
        result=subprocess.run(command,cwd=ROOT,text=True,capture_output=True)
        log.append({'command':command,'exit_code':result.returncode,'expected_exit_code':expected,
                    'stdout':result.stdout,'stderr':result.stderr})
        (args.out/'commands.json').write_text(json.dumps(log,indent=2)+'\n')
        if result.returncode!=expected:raise AssertionError(result.stdout+result.stderr)
        return json.loads(result.stdout)
    fixture=ROOT/'evals/fixtures/synthetic-c05'
    imported=cli('import','--manifest',str(fixture/'manifest.json'))
    extracted=cli('extract-terms','--document',imported['document_ids'][0])
    assert len(extracted['candidates'])==2 and extracted['status']=='needs_review'
    version=cli('propose-terms','--proposal',str(fixture/'proposal.json'),'--expected-revision','0','--key','synthetic-proposal')
    def calculate(v,real=False):
        return cli('calculate-contract','--version',v['version_id'],'--testing-date','2025-06-30',
                   '--as-of','2026-11-09T23:59:59+00:00','--mode','source_available',real=real)
    before=calculate(version);assert before['status']=='uncomputed'
    approved=cli('decide-terms','--version',version['version_id'],'--proposal-hash',version['proposal_hash'],
        '--expected-revision',str(version['revision']),'--decision','approve','--scope','synthetic_test',
        '--reason','Synthetic engineering fixture only; not practitioner review','--key','synthetic-approval','--attest-reviewed')
    result=calculate(version)
    assert result['status']=='computed' and result['value']['display_2dp']=='3.00'
    assert result['comparison']['headroom_ratio']['display_2dp']=='0.50'
    assert result['human_validation']=='pending'
    assert cli('contract-calculation','--id',result['calculation_id'])['current_validity']=='current'
    changed=deepcopy(version['proposal']);changed['unresolved']=['New proposed interpretation needs review']
    changed_path=args.out/'changed-proposal.json';changed_path.write_text(json.dumps(changed,indent=2)+'\n')
    newer=cli('propose-terms','--proposal',str(changed_path),'--expected-revision',str(approved['revision']),'--key','new-proposal')
    assert 'stale_approval' in calculate(version)['missing']
    assert calculate(newer)['status']=='uncomputed'
    assert cli('contract-calculation','--id',result['calculation_id'])['current_validity']=='stale_or_unapproved'
    history=cli('term-history','--version',newer['version_id'])
    assert len(history['versions'])==2 and len(history['decisions'])==1
    retry=cli('propose-terms','--proposal',str(changed_path),'--expected-revision',str(approved['revision']),'--key','new-proposal')
    assert retry['version_id']==newer['version_id'] and retry['revision']==newer['revision']
    stale=cli('decide-terms','--version',version['version_id'],'--proposal-hash',version['proposal_hash'],
        '--expected-revision',str(newer['revision']),'--decision','approve','--scope','synthetic_test',
        '--reason','Negative stale-approval test','--key','stale-approval','--attest-reviewed',expected=2)
    assert stale['code']=='stale_approval'
    real_result=None
    if args.real_manifest:
        manifest=json.loads(args.real_manifest.read_text())
        real_import=cli('import','--manifest',str(args.real_manifest.resolve()),real=True)
        ids=real_import['document_ids']
        amendment_id=next(identifier for identifier,doc in zip(ids,manifest['documents']) if doc['role']=='amendment')
        real_extract=cli('extract-terms','--document',amendment_id,real=True)
        assert real_extract['status']=='needs_review' and not real_extract['candidates']
        proposal={'schema_version':'0.1','issuer_id':manifest['issuer']['cik'],'family_id':manifest['family_id'],
            'facility_id':'unapproved-real-revolver','source_kind':'real_source','source_document_ids':ids,
            'borrower_names':['THE GEO GROUP, INC.','GEO CORRECTIONS HOLDINGS, INC.'],
            'consolidation_scope':'Unapproved; actual contractual scope requires qualified source review',
            'root_term':'total-leverage','effective_from':None,'effective_to':None,'testing_dates':['2025-06-30'],
            'measurement_period':{'start':'2024-07-01','end':'2025-06-30'},
            'terms':[{'term_id':'total-leverage','name':'Unresolved contractual total leverage','kind':'definition','unit':'ratio',
                      'value':None,'period':None,'formula':None,'definition_refs':[],'evidence':[],'unresolved':['contract definitions and inputs unavailable in these excerpts'],
                      'cap':None,'eligibility_period':None}],
            'thresholds':[],'exceptions':[],'unresolved':['Full operative agreement and exceptions require review']}
        path=args.out/'unapproved-real-proposal.json';path.write_text(json.dumps(proposal,indent=2)+'\n')
        real_version=cli('propose-terms','--proposal',str(path),'--expected-revision','0','--key','real-gap',real=True)
        real_result=calculate(real_version,real=True)
        assert real_result['status']=='uncomputed' and real_result['value'] is None and real_result['human_validation']=='pending'
        # No real-source approval command is executed.
    summary={'status':'passed','observed_at':datetime.now(timezone.utc).isoformat(),'commands':len(log),
        'synthetic_calculation':result,'new_version':newer['version_id'],'history_versions':len(history['versions']),
        'retry_and_stale_approval':'passed','real_source_calculation':real_result,
        'human_validation':'pending','notice':'Engineering proof only; synthetic positive calculation, real excerpts unapproved/uncomputed'}
    (args.out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps({'status':'passed','commands':len(log),'synthetic_ratio':result['value']['display_2dp'],
                      'synthetic_headroom':result['comparison']['headroom_ratio']['display_2dp'],
                      'stale_approval_rejected':True,'real_source_status':real_result['status'] if real_result else 'not_run',
                      'human_validation':'pending'},indent=2))


if __name__=='__main__':main()
