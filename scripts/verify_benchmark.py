"""Actual subprocess proof; caller replay predictions are explicitly not model outputs."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))


def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False)
    commands=[]
    def run(*argv,expected=0):
        cmd=[sys.executable,'-m','credit_monitor',*map(str,argv)]
        r=subprocess.run(cmd,capture_output=True,text=True)
        commands.append({'command':cmd,'exit_code':r.returncode,'stdout':r.stdout,'stderr':r.stderr})
        (a.out/'commands.json').write_text(json.dumps(commands,indent=2)+'\n')
        assert r.returncode==expected,(argv,r.stdout,r.stderr)
        return json.loads(r.stdout)
    panel=a.out/'panel';prepared=run('benchmark-prepare','--out',panel)
    report=run('benchmark-evaluate','--panel',panel)
    assert report['total_tasks']==prepared['tasks']==23 and report['oracle_matches']==23
    assert report['baseline_refusals']==23 and report['candidate_model']=='not_evaluated'
    m=json.loads((panel/'manifest.json').read_text());task=next(iter(m['tasks']))
    public=run('benchmark-input','--panel',panel,'--task',task)
    assert set(public)=={'schema_version','pre_text','post_text','table','questions'}
    assert run('benchmark-evaluate','--panel',panel)==report
    assert run('benchmark-prepare','--out',panel,expected=2)['code']=='benchmark_output_exists'
    assert run('benchmark-input','--panel',panel,'--task','../private/evaluator.json',expected=2)['code']=='unknown_benchmark_task'
    # Builder-authored deliberately wrong replay; never promoted to external/model annotations.
    from credit_monitor.evidence import fingerprint
    prediction={task:{'input_hash':fingerprint(public),'program':'add(0, 0)'}}
    pred=a.out/'synthetic-wrong-prediction.json';pred.write_text(json.dumps(prediction))
    scored=run('benchmark-evaluate','--panel',panel,'--predictions',pred)
    assert scored['total_tasks']==23 and scored['prediction_execution_matches']==0 and scored['predictions_kind']=='caller_supplied_replay'
    prediction[task]['input_hash']='0'*64;pred_bad=a.out/'synthetic-swapped-context.json';pred_bad.write_text(json.dumps(prediction))
    assert run('benchmark-evaluate','--panel',panel,'--predictions',pred_bad,expected=2)['code']=='benchmark_prediction_mismatch'
    path=panel/m['tasks'][task];raw=path.read_bytes();path.write_text('{}')
    assert run('benchmark-input','--panel',panel,'--task',task,expected=2)['code']=='benchmark_tampered'
    path.write_bytes(raw);assert sha256(path.read_bytes()).hexdigest()==m['files'][m['tasks'][task]]
    assert run('benchmark-input','--panel',panel,'--task',task)==public
    summary={'status':'passed','commands':len(commands),'tasks':23,'reference_program_execution_matches':23,
             'baseline_scope_refusals':23,'application_model':'not_evaluated','private_path_and_context_tamper':'rejected',
             'label_origin':'FinQA/ConvFinQA author-published development labels','replay_negatives':'builder-authored synthetic',
             'exposure':'public_development_not_sealed','operative_contract_validation':'pending'}
    (a.out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary,indent=2))


if __name__=='__main__':main()
