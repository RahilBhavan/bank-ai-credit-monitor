"""Pinned local-only dev panel construction; source acquisition is a separate explicit step."""
from hashlib import sha256
from pathlib import Path
from .benchmark import adapt, create_panel
from .evidence import CreditError, local_file, read_json

ROOT=Path(__file__).resolve().parents[1]
PIN=ROOT/'docs/implementation/benchmark-pin.json'


def prepare_panel(out):
    pin=read_json(PIN);pairs=[]
    for source in pin['sources']:
        path=local_file(ROOT,source['path'])
        if path.stat().st_size!=source['bytes'] or sha256(path.read_bytes()).hexdigest()!=source['sha256']:
            raise CreditError('benchmark_source_pin_mismatch','Acquired dataset differs from reviewed source pin')
        rows=read_json(path,16*1024*1024)
        if not isinstance(rows,list) or len(rows)<source['limit']:
            raise CreditError('invalid_benchmark_dataset','Dataset selection unavailable')
        for index,row in enumerate(rows[:source['limit']]):
            provenance={k:source[k] for k in ['repository','commit','sha256','exposure']}
            provenance['source_sha256']=provenance.pop('sha256')
            provenance['example_index']=index
            if source['dataset']=='FinQA':pairs.append(adapt(row,'FinQA',provenance))
            else:
                questions=row.get('annotation',{}).get('dialogue_break')
                if not isinstance(questions,list):raise CreditError('invalid_benchmark_conversation','Missing conversation turns')
                for turn in range(len(questions)):pairs.append(adapt(row,'ConvFinQA',provenance,turn))
    manifest=create_panel(pairs,out)
    return {'status':'prepared','panel':str(out),'tasks':len(manifest['tasks']),
            'public_input_schema':'financial-reasoning-input.v1','private_oracle_schema':'financial-reasoning-oracle.v1',
            'source_pin':str(PIN.relative_to(ROOT)),'exposure':pin['selection'],'candidate_model':'not_evaluated'}
