"""Displayed-input issuer reconciliation. No operative-contract approval capability."""
from contextlib import closing
from decimal import Decimal, localcontext
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from .evidence import CreditError, availability, canonical, fingerprint, local_file, now, read_json, timestamp
from .financial import decimal_value
from .store import write_blob

ROLES={'credit','contingent','put_liability','cash_offset','published_net_debt','base_ebitda','agreement_adjustment','issuer_ratio'}
REF=lambda x:{'ref':x}
FORMULA={'op':'divide','args':[{'op':'subtract','args':[{'op':'sum','args':[REF(x) for x in ['credit','contingent','put_liability']]},{'op':'min','args':[REF('cash_offset'),REF('cash_offset_limit')]}]}, {'op':'sum','args':[REF('base_ebitda'),REF('agreement_adjustment')]}]}
ORACLE_FIELDS={'schema_version','issuer_id','formula_id','formula','unit','unit_span','cash_offset_limit','cap_note_span','denominator_span','rounding','periods','exposure','independent_transcription','operative_contract_review'}


def bound_span(text,span,expected=None):
    if not isinstance(span,dict) or set(span)!={'start','end','quote'}:
        raise ValueError('missing_source_span')
    a,b=span['start'],span['end']
    if type(a) is not int or type(b) is not int or not 0<=a<b<=len(text) or text[a:b]!=span['quote']:
        raise ValueError('changed_source_span')
    if expected is not None and span['quote']!=expected:
        raise ValueError('value_or_locator_mismatch')


def evaluate(node,values):
    # Called only for the validated, fixed reviewed mapping. Fractions stay exact.
    if 'ref' in node:return values[node['ref']]
    args=[evaluate(a,values) for a in node['args']]
    op=node['op']
    if op=='sum':return sum(args,Fraction())
    if op=='min':return min(args)
    if op=='subtract':return args[0]-args[1]
    return args[0]/args[1]


def display_one_decimal(value):
    # Exact half-up quantization for nonnegative ratios, independent of Decimal context.
    scaled=value*10
    rounded=(2*scaled.numerator+scaled.denominator)//(2*scaled.denominator)
    return str(rounded//10)+'.'+str(rounded%10)


def reconstruct(payload,as_of,mode):
    cutoff=timestamp(as_of)
    if mode not in {'source_available','system_known'}:
        raise CreditError('invalid_mode','Use an explicit replay mode')
    base={'schema_version':'published-ratio-result.v1','status':'unresolved','value':None,'periods':[],
          'evidence_tier':'published_reconstruction','operative_contract_review':'pending','independent_transcription':'pending',
          'human_validation':'pending','as_of':as_of,'mode':mode,'input_hash':payload['input_hash'],
          'source_representation':payload['manifest']['representation'],'coverage':payload['manifest']['coverage'],
          'precision':'exact_on_displayed_rounded_inputs_not_unrounded_accounting_truth',
          'exposure':'development_exposed','builder':'gpt-6.1-sol owner thread','annotator':'same developer source transcription; not independent',
          'model_application_run':False,'basis':'source_available_reconstruction' if mode=='source_available' else 'actual_local_system_knowledge'}
    try:
        m=payload['manifest'];o=payload['oracle'];text=payload['source']
        if set(o)!=ORACLE_FIELDS or o['schema_version']!='published-ratio.v1':raise ValueError('unknown_or_missing_schema_field')
        if o['issuer_id']!=m['issuer_id'] or o['issuer_id']!='0001825155':raise ValueError('issuer_mismatch')
        if o['formula_id']!='telus-displayed-credit-reconciliation-v1' or o['formula']!=FORMULA:raise ValueError('unresolved_formula_mapping')
        if o['unit']!='USD_millions' or o['rounding']!='nearest_one_decimal_half_up':raise ValueError('unit_or_rounding_mismatch')
        if o['exposure']!='development_exposed' or o['independent_transcription']!='pending' or o['operative_contract_review']!='pending':raise ValueError('unsupported_evidence_authority')
        if availability(m)>cutoff:raise ValueError('filed_after_cutoff')
        if mode=='system_known' and max(timestamp(payload['ingested_at']),timestamp(m['captured_at']))>cutoff:raise ValueError('not_system_known')
        bound_span(text,o['unit_span'],'unit USD_millions')
        bound_span(text,o['cap_note_span'])
        if not o['cap_note_span']['quote'].startswith('cash_limit_note:'):raise ValueError('missing_cap_context')
        bound_span(text,o['denominator_span'])
        if not o['denominator_span']['quote'].startswith('denominator_basis:'):raise ValueError('missing_denominator_context')
        cap=o['cash_offset_limit']
        if set(cap)!={'value','span'}:raise ValueError('invalid_cap')
        bound_span(text,cap['span'],'cash_offset_limit '+cap['value'])
        cap_value=decimal_value(cap['value'])
        if cap_value!=150:raise ValueError('unreviewed_cap_mapping')
        if len(o['periods'])!=2 or {p['period'] for p in o['periods']}!={'2024-03-31','2023-12-31'}:raise ValueError('period_mismatch')
        results=[]
        for p in o['periods']:
            if set(p)!={'period','period_span','fields'} or set(p['fields'])!=ROLES:raise ValueError('missing_operand_or_period')
            bound_span(text,p['period_span'],'period '+p['period'])
            period_start=p['period_span']['end'];period_end=text.find('\nperiod ',period_start)
            if period_end<0:period_end=len(text)
            values={'cash_offset_limit':cap_value};refs=[]
            for role,f in p['fields'].items():
                if set(f)!={'value','span','period','measurement','original_locator'}:raise ValueError('invalid_field')
                expected_kind='trailing_12_months' if role in {'base_ebitda','agreement_adjustment'} else 'instant'
                if f['period']!=p['period'] or f['measurement']!=expected_kind:raise ValueError('field_period_mismatch')
                if not isinstance(f['original_locator'],str) or not f['original_locator']:raise ValueError('missing_original_locator')
                bound_span(text,f['span'],role+' '+f['value'])
                if not period_start<=f['span']['start']<f['span']['end']<=period_end:raise ValueError('wrong_period_locator')
                values[role]=decimal_value(f['value']);refs.append(f['span'])
            if any(values[k]<0 for k in ROLES-{'agreement_adjustment'}):raise ValueError('sign_mismatch')
            if values['agreement_adjustment']>0:raise ValueError('adjustment_sign_mismatch')
            numerator=evaluate(FORMULA['args'][0],values);denominator=evaluate(FORMULA['args'][1],values)
            if denominator<=0 or numerator!=values['published_net_debt']:raise ValueError('invalid_bridge_or_denominator')
            ratio=evaluate(FORMULA,values);display=display_one_decimal(ratio)
            if decimal_value(display)!=values['issuer_ratio']:raise ValueError('published_ratio_mismatch')
            with localcontext() as ctx:
                ctx.prec=32;approx=format(Decimal(ratio.numerator)/Decimal(ratio.denominator),'f')
            results.append({'period':p['period'],'numerator':ratio.numerator,'denominator':ratio.denominator,
                            'net_debt_millions':str(numerator),'adjusted_denominator_millions':str(denominator),
                            'approximation':approx,'display':display,'published_display':p['fields']['issuer_ratio']['value'],
                            'formula':o['formula'],'field_spans':refs,'source_url':m['source_url'],'accession':m['accession']})
        base.update(status='reproduced',periods=results)
    except (KeyError,TypeError,ValueError,ZeroDivisionError,CreditError) as exc:
        base['reasons']=[str(exc) if isinstance(exc,(ValueError,CreditError)) else 'missing_or_invalid_mapping']
    return base


def replay_published(raw, payload):
    """Replay a stored receipt from its canonical input, including timing checks."""
    from copy import deepcopy
    payload = deepcopy(payload)
    if not {'manifest','source','index','oracle'} <= payload.keys():
        raise CreditError('missing_published_input','Incomplete published receipt')
    if payload.get('input_hash') != raw['input_hash'] or not payload.get('ingested_at'):
        raise CreditError('missing_published_input', 'Published receipt or ingestion time missing')
    timestamp(payload['ingested_at'])
    if fingerprint({k:payload[k] for k in ['manifest','source','index','oracle']})!=raw['input_hash']:raise CreditError('memo_export_math_mismatch','Published input content hash differs')
    # Original result v1 retained source field iteration order in field_spans.
    # Canonical JSON sorts mapping keys; restore that recorded order without
    # changing source bytes, fields, spans, formula, arithmetic or result ID.
    periods={p['period']:p for p in raw['periods']}
    if raw['status']=='reproduced':
        for period in payload['oracle']['periods']:
            fields=period['fields'];ordered={}
            for span in periods[period['period']]['field_spans']:
                matches=[k for k,v in fields.items() if v['span']==span]
                if len(matches)!=1 or matches[0] in ordered:raise CreditError('memo_export_math_mismatch','Published span ordering is not a field permutation')
                ordered[matches[0]]=fields[matches[0]]
            if set(ordered)!=set(fields):raise CreditError('memo_export_math_mismatch','Published receipt omits field spans')
            period['fields']=ordered
    result=reconstruct(payload,raw['as_of'],raw['mode'])
    if fingerprint(result)!=raw['calculation_id']:raise CreditError('memo_export_math_mismatch','Published reconstruction differs')


class PublishedService:
    def __init__(self,store):
        self.store=store
        with closing(store.connect()) as db:
            db.executescript('''CREATE TABLE IF NOT EXISTS published_inputs(id TEXT PRIMARY KEY, ingested_at TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS published_calculations(id TEXT PRIMARY KEY, data TEXT NOT NULL);''')

    def load_fixture(self,path):
        path=Path(path).resolve();m=read_json(path)
        required={'schema_version','issuer_id','accession','source_url','index_url','filed_date','captured_at','representation','coverage','availability_basis','files','source_review'}
        if set(m)!=required or m['schema_version']!='published-source.v1' or set(m['files'])!={'source-transcription.txt','index-transcription.txt','ratio-oracle.json'}:
            raise CreditError('invalid_published_manifest','Unknown/missing manifest version/fields')
        if m['issuer_id']!='0001825155' or m['accession']!='0001628280-24-021939' or m['availability_basis']!='filing_date_conservative' or m['representation']!='developer_web_transcription':
            raise CreditError('unreviewed_source','This mapping supports only the exposed TELUS development transcription')
        if m['source_url']!='https://www.sec.gov/Archives/edgar/data/1825155/000162828024021939/q12024exhibit992.htm' or m['index_url']!='https://www.sec.gov/Archives/edgar/data/1825155/0001628280-24-021939-index.html':
            raise CreditError('source_identity_mismatch','Wrong SEC source identity')
        timestamp(m['captured_at']);availability(m)
        texts={}
        for name,expected in m['files'].items():
            file=local_file(path.parent,name)
            if file.stat().st_size>2*1024*1024:raise CreditError('input_too_large','Source exceeds limit')
            raw=file.read_bytes()
            if sha256(raw).hexdigest()!=expected:raise CreditError('source_hash_mismatch','Source/transcription/oracle changed')
            texts[name]=raw.decode('utf-8')
        index=texts['index-transcription.txt']
        for line in ['issuer '+m['issuer_id'],'accession '+m['accession'],'filed_date '+m['filed_date'],'exhibit q12024exhibit992.htm']:
            if line not in index.splitlines():raise CreditError('index_binding_mismatch','Filing metadata differs from retained index transcription')
        payload={'manifest':m,'source':texts['source-transcription.txt'],'index':index,'oracle':read_json(path.parent/'ratio-oracle.json')}
        key=write_blob(self.store.blobs,canonical(payload).encode())
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('INSERT OR IGNORE INTO published_inputs VALUES(?,?)',(key,now()))
            stamp=db.execute('SELECT ingested_at FROM published_inputs WHERE id=?',(key,)).fetchone()[0]
        raw=(self.store.blobs/key).read_bytes()
        if sha256(raw).hexdigest()!=key:raise CreditError('corrupt_published_input','Stored source differs')
        return {**payload,'input_hash':key,'ingested_at':stamp}

    def run(self,path,as_of,mode):
        result=reconstruct(self.load_fixture(path),as_of,mode);key=fingerprint(result)
        with closing(self.store.connect()) as db,db:
            db.execute('INSERT OR IGNORE INTO published_calculations VALUES(?,?)',(key,canonical(result)))
        return {'calculation_id':key,**result}

    def get(self,key):
        with closing(self.store.connect()) as db:row=db.execute('SELECT data FROM published_calculations WHERE id=?',(key,)).fetchone()
        if not row:raise CreditError('unknown_calculation','No published reconstruction with this ID')
        r=json.loads(row[0])
        if fingerprint(r)!=key:raise CreditError('corrupt_calculation','Published result hash differs')
        result = {'calculation_id':key,**r}
        replay_published(result, self.payload(r['input_hash']))
        return result

    def payload(self, key):
        with closing(self.store.connect()) as db:
            row = db.execute('SELECT ingested_at FROM published_inputs WHERE id=?',(key,)).fetchone()
        if not row:
            raise CreditError('missing_published_input','Source ingestion record unavailable')
        return {**json.loads(self.store.blob(key)), 'input_hash':key, 'ingested_at':row[0]}
