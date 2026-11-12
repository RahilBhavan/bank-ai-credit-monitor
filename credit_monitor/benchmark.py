"""Allow-list public financial reasoning inputs; private external oracles and bounded arithmetic.
No provider calls, upstream code execution, banking conclusions or answer-to-prediction shortcut.
"""
from fractions import Fraction
from decimal import Decimal
from pathlib import Path
import json
import os
import re
from .evidence import CreditError, canonical, fingerprint, local_file, read_json

GRAMMAR='bounded-financial-program-v1'
TOLERANCE=Fraction(1,100000)  # Declared local absolute execution tolerance; not official leaderboard parity.


def strings(value,limit=1000):
    if not isinstance(value,list) or len(value)>limit or any(not isinstance(x,str) or len(x)>50000 for x in value):
        raise CreditError('invalid_benchmark_source','Expected bounded plain text strings')
    return list(value)


def adapt(raw,dataset,provenance,turn=None):
    try:
        table=raw['table']
        if not isinstance(table,list) or len(table)>500 or any(not isinstance(row,list) or not row for row in table):
            raise CreditError('invalid_benchmark_source','Expected bounded table of plain text cells')
        visible={'schema_version':'financial-reasoning-input.v1','pre_text':strings(raw['pre_text']),
                 'post_text':strings(raw['post_text']),'table':[strings(row,100) for row in table]}
        if dataset=='FinQA':
            question=raw['qa']['question']
            if not isinstance(question,str) or not question or len(question)>10000:raise ValueError('question')
            visible['questions']=[question];program=raw['qa'].get('program');answer=raw['qa'].get('exe_ans');turn=0
        elif dataset=='ConvFinQA':
            ann=raw['annotation'];questions=strings(ann['dialogue_break'],100)
            if type(turn) is not int or not 0<=turn<len(questions):raise ValueError('turn')
            visible['questions']=questions[:turn+1]
            program=ann.get('turn_program',[None]*len(questions))[turn]
            answer=ann.get('exe_ans_list',[None]*len(questions))[turn]
        else:raise ValueError('unknown dataset')
        if program is not None and (not isinstance(program,str) or len(program)>10000):raise ValueError('program')
        if answer is not None and (isinstance(answer,bool) or not isinstance(answer,(str,int,float))):raise ValueError('answer')
        if not isinstance(raw['id'],str) or len(raw['id'])>500:raise ValueError('example identity')
        if len(canonical(visible).encode())>1024*1024:raise ValueError('input size')
        input_hash=fingerprint(visible)
        identity={'dataset':dataset,'example_id':raw['id'],'question_index':turn,
                  'input_hash':input_hash,'source':provenance}
        private={'schema_version':'financial-reasoning-oracle.v1','task_id':fingerprint(identity),**identity,
                 'program':program,'answer':str(answer) if answer is not None else None,
                 'label_status':'available' if program is not None and answer is not None else 'unavailable',
                 'labels_origin':'external_dataset_authors' if provenance['exposure']!='synthetic_test' else 'builder_synthetic_test',
                 'grammar':GRAMMAR,'absolute_tolerance':'0.00001','program_equivalence':'strict_normalized_tokens_not_symbolic_equivalence',
                 'unit_policy':'no_inferred_scale_conversion; units/period context retained as source text, not independently validated'}
        private['label_hash']=fingerprint({'program':private['program'],'answer':private['answer']})
        return visible,private
    except (KeyError,IndexError,TypeError,ValueError) as exc:
        raise CreditError('invalid_benchmark_source','Missing or incompatible source schema: '+str(exc))


def program_steps(program):
    if not isinstance(program,str) or not 0<len(program)<=10000:raise ValueError('missing_or_oversized_program')
    text=program.strip()
    if re.fullmatch(r'-?\d+(?:\.\d+)?',text):return [('select',text)]
    steps=[];position=0
    for match in re.finditer(r'([a-z_]+)\(([^()]*)\)',text):
        gap=text[position:match.start()]
        if gap.strip() != ('' if not steps else ','):raise ValueError('invalid_program_grammar')
        args=tuple(x.strip() for x in match[2].split(','))
        if len(args)!=2:raise ValueError('invalid_arity')
        steps.append((match[1],*args));position=match.end()
    if not steps or text[position:].strip() or len(steps)>32:raise ValueError('invalid_or_oversized_program')
    return steps


def execute_program(program):
    try:
        steps=program_steps(program);values=[]
        def number(token):
            if token.startswith('#'):
                if not re.fullmatch(r'#\d{1,2}',token) or int(token[1:])>=len(values):raise ValueError('invalid_prior_reference')
                return values[int(token[1:])]
            if token=='const_m1':token='-1'
            elif token.startswith('const_'):token=token[6:]
            if not re.fullmatch(r'-?\d{1,20}(?:\.\d{1,12})?',token):raise ValueError('invalid_number_or_constant')
            return Fraction(Decimal(token))
        for step in steps:
            op=step[0]
            if op not in {'select','add','subtract','multiply','divide'}:raise ValueError('unsupported_operator:'+op)
            a=number(step[1])
            if op=='select':value=a
            else:
                b=number(step[2])
                if op=='add':value=a+b
                elif op=='subtract':value=a-b
                elif op=='multiply':value=a*b
                else:value=a/b
            if max(abs(value.numerator).bit_length(),value.denominator.bit_length())>256:raise ValueError('arithmetic_size_limit')
            values.append(value)
        return {'status':'computed','numerator':values[-1].numerator,'denominator':values[-1].denominator,'grammar':GRAMMAR}
    except (ValueError,ZeroDivisionError) as exc:
        return {'status':'refused','reason':str(exc) or 'zero_denominator','grammar':GRAMMAR}


def answer_matches(result,answer):
    if result['status']!='computed' or answer is None:return False
    try:
        if not re.fullmatch(r'-?\d{1,30}(?:\.\d{1,12})?',answer):return False
        return abs(Fraction(result['numerator'],result['denominator'])-Fraction(Decimal(answer)))<=TOLERANCE
    except (ValueError,TypeError):return False


def score(public,private,prediction):
    if fingerprint(public)!=private['input_hash']:
        raise CreditError('benchmark_context_mismatch','Input/issuer/period context differs from evaluator binding')
    if fingerprint({'program':private['program'],'answer':private['answer']})!=private['label_hash']:
        raise CreditError('benchmark_oracle_mismatch','External label changed')
    oracle=execute_program(private['program'])
    if prediction is None:
        predicted={'status':'refused','reason':'no_question_to_supported_accounting_request_adapter'};program_match=False
    else:
        if set(prediction)!={'input_hash','program'} or prediction['input_hash']!=private['input_hash']:
            raise CreditError('benchmark_prediction_mismatch','Prediction must bind the same allowed input')
        predicted=execute_program(prediction['program'])
        try:program_match=program_steps(prediction['program'])==program_steps(private['program'])
        except ValueError:program_match=False
    return {'task_id':private['task_id'],'dataset':private['dataset'],'label_status':private['label_status'],
            'oracle_execution':oracle,'oracle_execution_match':answer_matches(oracle,private['answer']),
            'prediction_execution':predicted,'prediction_execution_match':answer_matches(predicted,private['answer']),
            'prediction_program_match':program_match}


def create_panel(pairs,root):
    """Fresh immutable local bundle; private evaluator never returned by read_input."""
    root=Path(root)
    if root.exists():raise CreditError('benchmark_output_exists','Use a fresh panel directory; never overwrite exposure/history')
    if not pairs or len(pairs)>2000:raise CreditError('invalid_panel','Expected bounded nonempty panel')
    ids=[o['task_id'] for _,o in pairs]
    if len(set(ids))!=len(ids):raise CreditError('duplicate_benchmark_task','Duplicate task identities')
    root.mkdir(parents=True,mode=0o700);(root/'inputs').mkdir(mode=0o700);(root/'private').mkdir(mode=0o700)
    files={};tasks={}
    def save(name,value):
        path=root/name;path.write_text(canonical(value)+'\n');os.chmod(path,0o600)
        from hashlib import sha256
        files[name]=sha256(path.read_bytes()).hexdigest()
    for public,private in pairs:
        if fingerprint(public)!=private['input_hash']:raise CreditError('benchmark_context_mismatch','Panel input differs')
        name='inputs/'+private['task_id']+'.json';save(name,public);tasks[private['task_id']]=name
    save('private/evaluator.json',[o for _,o in pairs])
    manifest={'schema_version':'financial-reasoning-panel.v1','tasks':tasks,'files':files,
              'exposure':'public_development_not_sealed','candidate_model':'not_evaluated',
              'warning':'Private evaluator is same-account local data, not OS isolation from an authorized builder'}
    (root/'manifest.json').write_text(canonical(manifest)+'\n');os.chmod(root/'manifest.json',0o600)
    return manifest


def checked_file(root,name,expected):
    from hashlib import sha256
    path=local_file(root,name)
    if path.is_symlink() or not path.is_file() or path.stat().st_size>32*1024*1024 or sha256(path.read_bytes()).hexdigest()!=expected:
        raise CreditError('benchmark_tampered','Missing/changed panel file')
    return read_json(path,32*1024*1024)


def read_input(root,task):
    root=Path(root);m=read_json(root/'manifest.json')
    if not re.fullmatch(r'[a-f0-9]{64}',task) or task not in m['tasks']:
        raise CreditError('unknown_benchmark_task','Unknown task')
    name=m['tasks'][task]
    if name!='inputs/'+task+'.json':raise CreditError('invalid_benchmark_input_path','Evaluator paths are not model input')
    value=checked_file(root,name,m['files'][name])
    if set(value)!={'schema_version','pre_text','post_text','table','questions'}:raise CreditError('invalid_benchmark_input','Unexpected input fields')
    return value


def evaluate_panel(root,predictions=None):
    root=Path(root);m=read_json(root/'manifest.json')
    private=checked_file(root,'private/evaluator.json',m['files']['private/evaluator.json'])
    predictions={} if predictions is None else predictions
    if not isinstance(predictions,dict) or not set(predictions)<=set(m['tasks']):raise CreditError('unknown_prediction_task','Unexpected prediction task')
    baseline=[];rows=[]
    for o in private:
        public=read_input(root,o['task_id']);baseline.append(score(public,o,None))
        rows.append(score(public,o,predictions.get(o['task_id'])))
    n=len(private)
    return {'schema_version':'financial-reasoning-report.v1','total_tasks':n,
            'oracle_matches':sum(r['oracle_execution_match'] for r in rows),
            'oracle_refusals':sum(r['oracle_execution']['status']=='refused' for r in rows),
            'missing_labels':sum(r['label_status']=='unavailable' for r in rows),
            'baseline':'current_accounting_scope_refusal_v1_not_a_language_reasoner',
            'baseline_refusals':sum(r['prediction_execution']['status']=='refused' for r in baseline),
            'candidate_model':'not_evaluated','predictions_kind':'caller_supplied_replay' if predictions else 'absent',
            'prediction_execution_matches':sum(r['prediction_execution_match'] for r in rows),
            'prediction_program_matches':sum(r['prediction_program_match'] for r in rows),
            'rows':rows,'denominator_policy':'all tasks including unsupported operators/missing labels/refusals',
            'execution_tolerance':'absolute 0.00001, no percent/unit conversion',
            'program_equivalence':'strict normalized tokens; not official symbolic equivalence',
            'domain_validation':'pending','exposure':'public_development_not_sealed'}
