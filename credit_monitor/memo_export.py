"""Atomic local memo export and pure offline source/arithmetic replay. No model/network."""
from contextlib import closing
from copy import deepcopy
from hashlib import sha256
import json,os,re,shutil,tempfile
from pathlib import Path
from .evidence import CreditError,timestamp,canonical,fingerprint,normalize,read_json
from .memo import REVIEW_NOTICE,MemoService,render_memo,review_status,check_calculation_time,check_documents,check_approval_scope


EVIDENCE_MEANING = 'source integrity and recorded arithmetic; not independent domain/identity validation'


def check_review_labels(packet):
    def require(ok):
        if not ok:
            raise CreditError('memo_export_history_mismatch', 'Unsupported review metadata')

    require(set(packet) - {'ingested_at'} == {'schema_version','view','documents','calculation_receipts',
                                              'review_history','versions','evidence_meaning'})
    require(packet['evidence_meaning'] == EVIDENCE_MEANING)
    document_fields = {
        'accession','filename','source_url','sha256','representation','role','filed_date',
        'captured_at','source_kind','coverage','predecessors','report_period','event_date',
        'availability_basis','issuer_id','issuer_name','family_id','currency','parser_version',
        'text_sha256','available_upper_bound','metadata_origin','ingest_status','parse_issues',
        'approval_state','effectiveness_status','document_id',
    }
    for doc in packet['documents']:
        require(set(doc) == document_fields)
        require(doc['approval_state'] == 'unreviewed' and doc['effectiveness_status'] == 'unknown')
    stamps = packet.get('ingested_at', {})
    require(isinstance(stamps, dict) and stamps.keys() <= {d['document_id'] for d in packet['documents']})
    for stamp in stamps.values():
        timestamp(stamp)
    for receipt in packet['calculation_receipts']:
        extra = {'contract':'proposal', 'accounting':'facts', 'published':'payload'}[receipt['reference']['kind']]
        require(set(receipt) == {'record','reference',extra})
        if extra == 'payload':
            require(set(receipt['payload']) == {'manifest','source','index','oracle','input_hash','ingested_at'})
    for version in packet['versions']:
        require(set(version) == {'body','body_hash','revision'})
    view = packet['view']
    require(set(view) == {'memo_id','revision','body_hash','status','body','calculations','human_validation'})
    for calc in view['calculations'].values():
        require(set(calc) == {'reference','status','value','published_periods','record','human_validation'})
        require(calc['human_validation'] == 'pending')
    previous = None
    for index, event in enumerate(packet['review_history']):
        require(set(event) == {'revision','action','subject','recorded_at','body_hash'})
        actions = {'review_claim','dispose_unknown','edit_claim','refresh_sources'} if index else {'created'}
        require(event['action'] in actions and re.fullmatch(r'osuid:[0-9]+', event['subject']))
        stamp = timestamp(event['recorded_at'])
        require(previous is None or stamp >= previous)
        previous = stamp
    prior = None
    for index, version in enumerate(packet['versions']):
        require(version['revision'] == index)
        current = version['body']
        if prior is not None:
            check_transition(prior, current, packet['review_history'][index], require)
        prior = current
        body = version['body']
        require(set(body) == {'schema_version','title','context','as_of','mode','source_binding',
                              'claims','open_items','origin_run','human_validation','notice'})
        require(body['schema_version'] == 'review-memo.v1' and body['notice'] == REVIEW_NOTICE)
        context = body['context']
        require(set(context) == {'schema_version','issuer_id','document_ids','calculation_refs',
                                 'family_id','facility_id','request','max_steps'})
        require(context['schema_version'] == 'model-context.v1')
        for ref in context['calculation_refs']:
            require(set(ref) == {'kind','id'} and ref['kind'] in ('contract','accounting','published'))
        require(body['human_validation'] == 'pending')
        for claim in body['claims']:
            fields = {'kind','text','evidence','contrary_evidence','calculation_refs'}
            require(set(claim) == fields | {'claim_id','review_state','review_reason','review_subject'})
            require(claim['claim_id'] == fingerprint({k: claim[k] for k in fields}))
            require(claim['review_state'] in ('proposed','approved','rejected'))
            if claim['review_state'] == 'proposed':
                require(claim['review_reason'] is None and claim['review_subject'] is None)
            else:
                require(version['revision'] > 0 and claim['review_reason'] and claim['review_subject'])
        for item in body['open_items']:
            require(set(item) == {'question','item_id','reason','disposition'})
            require(item['item_id'] == fingerprint(item['question']))
            require(item['disposition'] in (None,'investigate','acknowledge_unknown'))
            if item['disposition'] is None:
                require(item['reason'] is None)
            else:
                require(version['revision'] > 0 and item['reason'])


def check_transition(prior, current, event, require):
    """Only one local operator action may separate consecutive snapshots."""
    expected = deepcopy(prior)
    action = event['action']
    if action == 'refresh_sources':
        expected['source_binding'] = current['source_binding']
        for c in expected['claims']:
            c.update(review_state='proposed', review_reason=None, review_subject=None)
        for q in expected['open_items']:
            q.update(disposition=None, reason=None)
        question = 'Source inventory changed; inspect new evidence before using retained claims'
        if prior['source_binding'] != current['source_binding'] and not any(
                q['question'] == question for q in expected['open_items']):
            expected['open_items'].append(dict(item_id=fingerprint(question), question=question,
                                               disposition=None, reason=None))
    else:
        key = 'open_items' if action == 'dispose_unknown' else 'claims'
        require(len(prior[key]) == len(current[key]) > 0)
        changed = [i for i, old in enumerate(prior[key]) if old != current[key][i]]
        require(len(changed) <= 1)
        # Repeating a valid decision with the same reason can be a no-op.
        eligible = False
        for i in changed or range(len(current[key])):
            row = current[key][i]
            if action == 'review_claim' and row['review_subject'] == event['subject']:
                expected[key][i].update({k: row[k] for k in ('review_state','review_subject','review_reason')})
            elif action == 'dispose_unknown' and row['disposition']:
                expected[key][i].update(disposition=row['disposition'], reason=row['reason'])
            elif action == 'edit_claim' and row['review_state'] == 'proposed':
                expected[key][i] = row
            else:
                continue
            eligible = True
            break
        require(eligible)
    require(expected == current)


def export_memo(store,key,out):
    out=Path(out).resolve()
    if out.exists():raise CreditError('memo_export_exists','Use fresh export directory')
    service=MemoService(store);view=service.get(key);body=view['body'];selected=service.proposals.context(body['context'])
    docs=list(selected.values())
    with closing(store.connect()) as db:
        versions=[{'revision':r[0],'body':json.loads(r[1]),'body_hash':r[2]} for r in db.execute('SELECT revision,data,data_hash FROM memo_versions WHERE memo_id=? ORDER BY revision',(key,))]
    calculations={}
    for version in versions:calculations.update(service.view(key,version['revision'],version['body'])['calculations'])
    records=[]
    for result in calculations.values():
        ref=result['reference'];raw=result['record'];receipt={'reference':ref,'record':raw}
        if ref['kind']=='contract':
            from .term_store import TermService
            receipt['proposal']=TermService(store).get(raw['version_id'])['proposal']
        elif ref['kind']=='accounting':
            ids=set()
            for part in raw['inputs'].values():
                if part.get('fact'):ids.add(part['fact']['fact_id'])
                ids.update(r['fact_id'] for r in part['history']+part['rejected'])
            receipt['facts']=[r for r in service.financial.records() if r['fact_id'] in ids]
        else:
            from .published import PublishedService, replay_published
            receipt['payload'] = PublishedService(store).payload(raw['input_hash'])
            replay_published(raw, receipt['payload'])
        records.append(receipt)
    packet={'schema_version':'memo-replay.v1','view':view,'documents':docs,'ingested_at':service.ingestion_times(selected),'calculation_receipts':records,'review_history':service.history(key),'versions':versions,'evidence_meaning':EVIDENCE_MEANING}
    out.parent.mkdir(parents=True,exist_ok=True);stage=Path(tempfile.mkdtemp(prefix='.memo-stage-',dir=out.parent))
    try:
        (stage/'blobs').mkdir()
        for doc in docs:
            for field in ['sha256','text_sha256']:(stage/'blobs'/doc[field]).write_bytes(store.blob(doc[field]))
        (stage/'memo.json').write_text(canonical(packet)+'\n');(stage/'memo.md').write_text(render_memo(view))
        files={str(p.relative_to(stage)):sha256(p.read_bytes()).hexdigest() for p in stage.rglob('*') if p.is_file()}
        (stage/'manifest.json').write_text(canonical({'schema_version':'memo-export.v1','files':files})+'\n')
        for path in stage.rglob('*'):
            if path.is_file():
                with path.open('rb') as handle:os.fsync(handle.fileno())
        os.rename(stage,out)
    finally:
        if stage.exists():shutil.rmtree(stage)
    return {'status':'exported','memo_id':key,'revision':view['revision'],'out':str(out),'memo_status':view['status'],'human_validation':'pending'}


def verify_memo(out):
    from .evidence import local_file
    out=Path(out).resolve();manifest=read_json(out/'manifest.json')
    if set(manifest)!={'schema_version','files'} or manifest['schema_version']!='memo-export.v1' or not {'memo.json','memo.md'}<=set(manifest['files']):raise CreditError('invalid_memo_export','Unknown export manifest')
    if len(manifest['files'])>1000:raise CreditError('invalid_memo_export','Bounded bundle required')
    for name,expected in manifest['files'].items():
        path=local_file(out,name)
        if path.is_symlink() or not path.is_file() or path.stat().st_size>32*1024*1024 or sha256(path.read_bytes()).hexdigest()!=expected:raise CreditError('memo_export_tampered','Export file differs')
    packet=read_json(out/'memo.json',32*1024*1024)
    if packet['schema_version']!='memo-replay.v1':raise CreditError('invalid_memo_export','Unknown replay schema')
    docs={d['document_id']:d for d in packet['documents']};texts={}
    for doc in docs.values():
        for field in ['sha256','text_sha256']:
            name='blobs/'+str(doc[field])
            if not re.fullmatch(r'blobs/[a-f0-9]{64}',name) or name not in manifest['files']:raise CreditError('invalid_memo_export','Content-addressed listed source required')
        raw=local_file(out,'blobs/'+doc['sha256']).read_bytes();text=local_file(out,'blobs/'+doc['text_sha256']).read_bytes()
        if sha256(raw).hexdigest()!=doc['sha256'] or sha256(text).hexdigest()!=doc['text_sha256']:raise CreditError('memo_export_source_mismatch','Source hash differs')
        normalized,_=normalize(raw,doc['representation'])
        if normalized.encode()!=text:raise CreditError('memo_export_parser_mismatch','Normalization differs from archived text')
        texts[doc['document_id']]=text.decode()
    view=packet['view'];body=view['body']
    # Offline evidence can require staleness but cannot disprove a live source change.
    stale = any(c['status'] == 'stale' for c in view['calculations'].values())
    if (view.get('human_validation') != 'pending' or body.get('human_validation') != 'pending'
            or (view.get('status') != 'stale' and (stale or view.get('status') != review_status(body)))):
        raise CreditError('memo_export_status_mismatch', 'Unsupported validation or review status')
    if fingerprint(body)!=view['body_hash']:raise CreditError('memo_export_body_mismatch','Memo body differs')
    for claim in body['claims']:
        for span in claim['evidence']+claim['contrary_evidence']:
            d=docs.get(span['document_id']);text=texts.get(span['document_id'],'')
            if not d or d['text_sha256']!=span['text_sha256'] or text[span['start_char']:span['end_char']]!=span['quote']:raise CreditError('memo_export_span_mismatch','Claim evidence differs')
    for version in packet['versions']:
        if fingerprint(version['body'])!=version['body_hash']:raise CreditError('memo_export_history_mismatch','Historical body changed')
    by_revision={v['revision']:v['body_hash'] for v in packet['versions']}
    if by_revision.get(0) != view['memo_id'] or set(by_revision) != set(range(len(packet['versions']))) or view['revision'] != len(by_revision)-1:
        raise CreditError('memo_export_history_mismatch','Memo identity or revision chain differs')
    events = packet.get('review_history')
    if (by_revision[view['revision']] != view['body_hash']
            or not isinstance(events, list) or len(events) != len(by_revision)):
        raise CreditError('memo_export_history_mismatch','Expected one review event per revision')
    for revision, event in enumerate(events):
        if (not isinstance(event, dict) or type(event.get('revision')) is not int
                or event['revision'] != revision or event.get('body_hash') != by_revision[revision]):
            raise CreditError('memo_export_history_mismatch','Review events differ from revisions')
    try:
        check_review_labels(packet)
    except (KeyError, TypeError, ValueError) as exc:
        raise CreditError('memo_export_history_mismatch','Malformed review metadata') from exc
    references={fingerprint(r) for c in body['claims'] for r in c['calculation_refs']}
    if set(view['calculations'])!=references:raise CreditError('memo_export_math_mismatch','Rendered calculation references differ')
    receipts={fingerprint(r['reference']):r for r in packet['calculation_receipts']}
    if len(receipts)!=len(packet['calculation_receipts']):raise CreditError('memo_export_math_mismatch','Duplicate receipts')
    referenced = set()
    for version in packet['versions']:
        historical = version['body']
        if (historical['as_of'], historical['mode']) != (body['as_of'], body['mode']) or body['mode'] not in {'source_available','system_known'}:
            raise CreditError('memo_cutoff','Memo replay policy changed')
        if set(historical['context']['document_ids']) != set(docs):
            raise CreditError('memo_cutoff','Document selection differs from review')
        check_documents(docs, packet.get('ingested_at',{}), body['as_of'], body['mode'])
        for claim in historical['claims']:
            if claim['review_state']=='approved':
                check_approval_scope(claim)
            for ref in claim['calculation_refs']:
                key = fingerprint(ref)
                referenced.add(key)
                if key not in receipts or ref not in historical['context']['calculation_refs']:
                    raise CreditError('memo_export_math_mismatch','Missing or unselected receipt')
                check_calculation_time(receipts[key]['record'],body['as_of'],body['mode'])
    if set(receipts) != referenced:
        raise CreditError('memo_export_math_mismatch','Unreferenced receipt')
    for refkey,display in view['calculations'].items():
        receipt=receipts.get(refkey)
        if not receipt or receipt['record']!=display['record'] or receipt['reference']!=display['reference'] or display['status'] not in {'stale',receipt['record']['status']}:raise CreditError('memo_export_math_mismatch','Display not bound to receipt')
        raw=receipt['record'];expected=None if display['status'] in {'stale','uncomputed'} else raw.get('value')
        if display['value']!=expected or display['published_periods']!=(raw.get('periods',[]) if display['status']!='stale' else []):raise CreditError('memo_export_math_mismatch','Displayed numbers differ')
    for receipt in packet['calculation_receipts']:
        ref=receipt['reference'];record=receipt['record'];unsigned={k:v for k,v in record.items() if k!='calculation_id'}
        if (ref['kind']!='contract' and record.get('calculation_id')!=ref['id']) or fingerprint(unsigned)!=ref['id']:raise CreditError('memo_export_math_mismatch','Receipt identity differs')
        ref=receipt['reference'];raw=receipt['record']
        if ref['kind']=='contract':
            from .terms import evaluate
            result=evaluate(receipt['proposal'],raw['testing_date'])
            if raw['status']=='computed' and (result['status']!='computed' or result['value']!=raw['value'] or result['formula_trace']!=raw['formula_trace']):raise CreditError('memo_export_math_mismatch','Contract draft arithmetic differs')
            if raw['status']=='uncomputed' and raw['value'] is not None:raise CreditError('memo_export_math_mismatch','Uncomputed has a value')
        elif ref['kind']=='accounting':
            from .financial import calculate
            result=calculate(receipt['facts'],raw['issuer_id'],raw['start'],raw['end'],raw['as_of'],raw['mode'],raw['source_kind'])
            if fingerprint(result)!=ref['id']:raise CreditError('memo_export_math_mismatch','Accounting replay differs')
        else:
            from .published import replay_published
            payload = receipt.get('payload')
            if not isinstance(payload,dict) or payload.get('manifest',{}).get('issuer_id') != body['context']['issuer_id']:
                raise CreditError('memo_export_math_mismatch','Published source missing or issuer differs')
            replay_published(raw, payload)
    if render_memo(view)!=(out/'memo.md').read_text():raise CreditError('memo_export_render_mismatch','Rendered memo differs')
    return {'status':'verified','memo_id':view['memo_id'],'revision':view['revision'],'claims':len(body['claims']),'calculation_receipts':len(packet['calculation_receipts']),
            'human_validation':'pending','notice':'Offline source/arithmetic replay, not independent approval, semantic or operative validity'}
