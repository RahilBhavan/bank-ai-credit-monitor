"""End-to-end synthetic amendment-impact CLI evidence. No real operator/domain approval."""
from copy import deepcopy
import argparse
import json
from pathlib import Path
import subprocess
import sys


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--out',type=Path,required=True);a=parser.parse_args()
    a.out.mkdir(parents=True,exist_ok=False);commands=[]
    def run(*args,expected=0):
        command=[sys.executable,'-m','credit_monitor','--store',str(a.out/'store'),*map(str,args)]
        result=subprocess.run(command,capture_output=True,text=True)
        commands.append({'command':command,'exit_code':result.returncode,'stdout':result.stdout,'stderr':result.stderr})
        (a.out/'commands.json').write_text(json.dumps(commands,indent=2)+'\n')
        assert result.returncode==expected,(command,result.stdout,result.stderr)
        return json.loads(result.stdout)
    fixture=Path('evals/fixtures/synthetic-impact');day='2025-06-30';cutoff='2027-01-01T00:00:00Z'
    run('import','--manifest',fixture/'manifest.json')
    v=run('propose-terms','--proposal',fixture/'proposal.json','--expected-revision',0,'--key','base')
    def approve(v,key):
        return run('decide-terms','--version',v['version_id'],'--proposal-hash',v['proposal_hash'],'--expected-revision',v['revision'],
                   '--decision','approve','--scope','synthetic_test','--reason','Synthetic engineering fixture only','--key',key,'--attest-reviewed')
    v=approve(v,'base-approve')
    def capture(v,expected=0):return run('dependency-capture','--version',v['version_id'],'--testing-date',day,'--as-of',cutoff,'--mode','source_available',expected=expected)
    before=capture(v);assert before==capture(v)
    assert len(before['drafts']['leverage']['trace'])==3
    run('import','--manifest',fixture/'amendment-manifest.json')
    path=fixture/'definition-mutation.json'
    new=run('propose-terms','--proposal',path,'--expected-revision',v['revision'],'--key','mutated')
    unapproved=capture(new);assert unapproved['drafts']['leverage']['status']=='uncomputed'
    new=approve(new,'mutated-approve');after=capture(new)
    report=run('dependency-compare','--before',before['graph_id'],'--after',after['graph_id'])
    assert report['affected_roots']==['leverage'] and report['unaffected_roots']==['secondary']
    assert report['drafts']['secondary']['data_hash_retained'] and report['old_whole_review_authority_invalidated']
    assert report['drafts']['leverage']['before']['value']['display_2dp']=='3.00'
    assert report['drafts']['leverage']['after']['value']['display_2dp']=='2.40'
    assert run('dependency-compare','--before',before['graph_id'],'--after',after['graph_id'])==report
    historical=run('dependency-impact','--id',report['impact_id']);assert historical['impact_id']==report['impact_id']
    assert run('dependency-graph','--id',before['graph_id'])==before
    stale=run('dependency-replay','--graph',before['graph_id'],'--testing-date',day,'--as-of',cutoff,'--mode','source_available')
    assert stale['status']=='uncomputed' and stale['current_authority']=='invalidated_or_unapproved'
    assert capture(v,expected=2)['code']=='superseded_term_version'
    contract=run('calculate-contract','--version',v['version_id'],'--testing-date',day,'--as-of',cutoff,'--mode','source_available')
    assert contract['status']=='uncomputed'
    known=run('dependency-replay','--graph',after['graph_id'],'--testing-date',day,'--as-of','2025-08-03T00:00:00Z','--mode','system_known')
    assert known['temporal_state']=='not_system_known'
    (a.out/'impact-report.json').write_text(json.dumps(report,indent=2)+'\n')
    summary={'status':'passed','commands':len(commands),'source_kind':'synthetic','changed_draft':'3.00 → 2.40',
             'unaffected_draft_data_hash':'retained','old_whole_review_authority':'invalidated',
             'supporting_dependency_slice':report['drafts']['leverage']['minimal_dependency_slice'],
             'real_amendment_or_domain_validation':'pending'}
    (a.out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary,indent=2))


if __name__=='__main__':main()
