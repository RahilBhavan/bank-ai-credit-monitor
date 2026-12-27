"""Versioned atomic claim review and source-bound memo assembly; all review is local operator attestation."""
from contextlib import closing
from copy import deepcopy
import json
from .evidence import CreditError,canonical,eligible,fingerprint,now,timestamp
from .model_boundary import ProposalService
from .term_store import local_subject


REVIEW_NOTICE = 'Local operator review; qualifications/operative validity not independently established'
PUBLISHED_OBSERVATION = 'The displayed leverage matches the issuer reconciliation.'


def review_status(body):
    reviewed = (body['claims'] and all(c['review_state'] == 'approved' for c in body['claims'])
                and all(q['disposition'] in {'investigate', 'acknowledge_unknown'} for q in body['open_items']))
    return 'reviewed' if reviewed else 'draft'


def check_approval_scope(claim):
    # A reported reconciliation can substantiate only its own arithmetic.
    if any(r['kind']=='published' for r in claim['calculation_refs']):
        if claim['kind'] != 'observation' or claim['text'] != PUBLISHED_OBSERVATION:
            raise CreditError('published_claim_scope','Only the reconciled disclosure can be approved here')


def check_calculation_time(record, as_of, mode):
    # A receipt can support a later review under the same knowledge policy.
    # Switching policies requires a new calculation, even for the same date.
    recorded = record.get('as_of') or record.get('cutoff')
    if record.get('mode') != mode or not recorded or timestamp(recorded) > timestamp(as_of):
        raise CreditError('memo_cutoff', 'Recalculate using the memo evidence mode and cutoff')
    if record.get('evidence_tier') == 'published_reconstruction' and record['status'] != 'reproduced':
        raise CreditError('memo_cutoff', 'Published inputs unavailable or unresolved')


def check_documents(docs, ingested, as_of, mode):
    cutoff = timestamp(as_of)
    if mode not in {'source_available', 'system_known'}:
        raise CreditError('invalid_mode', 'Explicit cutoff mode required')
    for key, doc in docs.items():
        ok, reason = eligible(doc, cutoff, mode)
        if not ok:
            raise CreditError('memo_cutoff', reason)
        if mode == 'system_known' and (key not in ingested or timestamp(ingested[key]) > cutoff):
            raise CreditError('memo_cutoff', 'Document not ingested by the review cutoff')


class MemoService:
    def __init__(self,store):
        self.store=store;self.proposals=ProposalService(store)
        from .financial_store import FinancialService
        self.financial=FinancialService(store)
        with closing(store.connect()) as db:db.executescript('''
            CREATE TABLE IF NOT EXISTS memos(id TEXT PRIMARY KEY,revision INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS memo_versions(memo_id TEXT NOT NULL,revision INTEGER NOT NULL,data TEXT NOT NULL,data_hash TEXT NOT NULL,PRIMARY KEY(memo_id,revision));
            CREATE TABLE IF NOT EXISTS memo_events(id INTEGER PRIMARY KEY,memo_id TEXT NOT NULL,revision INTEGER NOT NULL,data TEXT NOT NULL);''')

    def source_binding(self,context):
        docs=self.store.documents(context['issuer_id'])
        return fingerprint([d for d in docs if d['family_id']==context['family_id']])

    def create(self,context,proposal,as_of,mode,title='Credit investigation memo',run_id=None):
        if not isinstance(title,str) or not 1<=len(title)<=200:raise CreditError('invalid_memo_title','Bounded title required')
        docs=self.proposals.context(context);validated=self.proposals.validate_proposal(proposal,context,docs);cut=timestamp(as_of)
        self.check_references(context, docs, as_of, mode)
        claims=[]
        for c in validated['claims']:claims.append({'claim_id':fingerprint(c),**c,'review_state':'proposed','review_reason':None,'review_subject':None})
        if len({c['claim_id'] for c in claims})!=len(claims):raise CreditError('duplicate_claims','Atomic claims must be unique')
        questions=list(validated['unresolved'])+['Source coverage incomplete: '+d['document_id'] for d in docs.values() if d['coverage']!='complete_document']
        body={'schema_version':'review-memo.v1','title':title,'context':context,'as_of':cut.isoformat(),'mode':mode,'source_binding':self.source_binding(context),
              'claims':claims,'open_items':[{'item_id':fingerprint(q),'question':q,'disposition':None,'reason':None} for q in sorted(set(questions))],
              'origin_run':run_id,'human_validation':'pending','notice':REVIEW_NOTICE}
        key=fingerprint(body)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE');old=db.execute('SELECT revision FROM memos WHERE id=?',(key,)).fetchone()
            if not old:
                db.execute('INSERT INTO memos VALUES(?,0)',(key,));self.write_version(db,key,0,body,'created')
        return self.get(key)

    def from_published(self, key, as_of, mode):
        from .published import PublishedService
        result = PublishedService(self.store).get(key)
        check_calculation_time(result, as_of, mode)
        ref = {'kind':'published', 'id':key}
        context = dict(schema_version='model-context.v1', issuer_id='0001825155',
                       document_ids=[], calculation_refs=[ref], family_id='published-leverage',
                       facility_id='not-operative', request='Review reported leverage', max_steps=1)
        claim = dict(kind='observation', text=PUBLISHED_OBSERVATION,
                     evidence=[], contrary_evidence=[], calculation_refs=[ref])
        questions = ['What explains the change in agreement adjustments?',
                     'Check the transcription against the original exhibit.',
                     'Obtain the operative terms and approved inputs before assessing compliance.']
        return self.create(context, dict(claims=[claim], unresolved=questions), as_of, mode,
                           'TELUS International (Cda) Inc. — reported leverage')

    def from_run(self,run_id,as_of,mode,title='Credit investigation memo'):
        run=self.proposals.get(run_id)
        if run['status']!='completed' or not run['proposal']:raise CreditError('partial_model_output','Completed validated proposal required')
        proposal={k:run['proposal'][k] for k in ['claims','unresolved']}
        return self.create(run['identity']['context'],proposal,as_of,mode,title,run_id)

    def write_version(self,db,key,revision,body,action):
        db.execute('INSERT INTO memo_versions VALUES(?,?,?,?)',(key,revision,canonical(body),fingerprint(body)))
        event={'action':action,'subject':local_subject(),'recorded_at':now(),'body_hash':fingerprint(body)}
        db.execute('INSERT INTO memo_events(memo_id,revision,data) VALUES(?,?,?)',(key,revision,canonical(event)))

    def load(self,db,key,revision=None):
        current=db.execute('SELECT revision FROM memos WHERE id=?',(key,)).fetchone()
        if not current:raise CreditError('unknown_memo','Unknown memo')
        revision=current[0] if revision is None else revision
        row=db.execute('SELECT data,data_hash FROM memo_versions WHERE memo_id=? AND revision=?',(key,revision)).fetchone()
        if not row:raise CreditError('unknown_memo_revision','Unknown revision')
        body=json.loads(row[0])
        if fingerprint(body)!=row[1]:raise CreditError('corrupt_memo','Memo content hash mismatch')
        return revision,body

    def ingestion_times(self, docs):
        with closing(self.store.connect()) as db:
            return {key: stamp for key, stamp in db.execute(
                "SELECT resource_id, recorded_at FROM events WHERE kind='document_imported'")
                if key in docs}

    def check_references(self, context, docs, as_of, mode):
        check_documents(docs, self.ingestion_times(docs), as_of, mode)
        for ref in context['calculation_refs']:
            result = self.proposals.tool('read_calculation',ref,context,docs,'memo-check',0)['result']
            check_calculation_time(result, as_of, mode)

    def calculation(self,ref,context,docs,body):
        response=self.proposals.tool('read_calculation',ref,context,docs,'memo-render',0);result=response['result']
        check_calculation_time(result, body['as_of'], body['mode'])
        stale=response.get('current_validity')=='stale_or_unapproved'
        if ref['kind']=='accounting':
            from .financial import calculate
            current=calculate(self.financial.records(),result['issuer_id'],result['start'],result['end'],result['as_of'],result['mode'],result['source_kind'])
            stale=fingerprint(current)!=result['calculation_id']
        return {'reference':ref,'status':'stale' if stale else result['status'],'value':None if stale or result['status'] not in {'computed','reproduced'} else result.get('value'),
                'published_periods':result.get('periods',[]) if not stale else [],'record':result,'human_validation':'pending'}

    def view(self,key,revision,body):
        docs=self.proposals.context(body['context']);stale=self.source_binding(body['context'])!=body['source_binding'];calculations={}
        check_documents(docs, self.ingestion_times(docs), body['as_of'], body['mode'])
        for claim in body['claims']:
            if claim['review_state']=='approved':
                check_approval_scope(claim)
            for ref in claim['calculation_refs']:
                r=self.calculation(ref,body['context'],docs,body);calculations[fingerprint(ref)]=r;stale|=r['status']=='stale'
        return {'memo_id':key,'revision':revision,'body_hash':fingerprint(body),'status':'stale' if stale else review_status(body),
                'body':body,'calculations':calculations,'human_validation':'pending'}

    def get(self,key,revision=None):
        with closing(self.store.connect()) as db:r,body=self.load(db,key,revision)
        return self.view(key,r,body)

    def change(self,key,expected,action,payload):
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE');revision,body=self.load(db,key)
            if type(expected) is not int or revision!=expected:raise CreditError('revision_conflict','Reload memo before editing')
            body=deepcopy(body)
            self.check_references(body['context'], self.proposals.context(body['context']),
                                  body['as_of'], body['mode'])
            stale=self.source_binding(body['context'])!=body['source_binding']
            if action!='refresh_sources' and stale:raise CreditError('stale_memo_sources','Refresh source binding and re-review')
            if action=='review_claim':
                if set(payload)!={'claim_id','decision','reason'} or payload['decision'] not in {'approved','rejected'} or not isinstance(payload['reason'],str) or not 1<=len(payload['reason'].strip())<=1000:raise CreditError('invalid_claim_review','Decision and bounded reason required')
                claim=next((c for c in body['claims'] if c['claim_id']==payload['claim_id']),None)
                if not claim:raise CreditError('unknown_memo_claim','Claim absent')
                docs=self.proposals.context(body['context'])
                for ref in claim['calculation_refs']:
                    if self.calculation(ref,body['context'],docs,body)['status']=='stale':raise CreditError('stale_memo_calculation','Refresh calculation reference')
                if payload['decision']=='approved':
                    check_approval_scope(claim)
                claim.update(review_state=payload['decision'],review_reason=payload['reason'],review_subject=local_subject())
            elif action=='dispose_unknown':
                if set(payload)!={'item_id','disposition','reason'} or payload['disposition'] not in {'investigate','acknowledge_unknown','resolved_with_evidence'} or not isinstance(payload['reason'],str) or not 1<=len(payload['reason'].strip())<=1000:raise CreditError('invalid_disposition','Disposition and reason required')
                if payload['disposition']=='resolved_with_evidence':raise CreditError('resolution_requires_edit','Add cited evidence in a new proposal before resolving; no unsupported resolution')
                item=next((q for q in body['open_items'] if q['item_id']==payload['item_id']),None)
                if not item:raise CreditError('unknown_open_item','Question absent')
                item.update(disposition=payload['disposition'],reason=payload['reason'])
            elif action=='edit_claim':
                if set(payload)!={'claim_id','claim'}:raise CreditError('invalid_claim_edit','Closed atomic claim edit required')
                docs=self.proposals.context(body['context']);self.proposals.validate_proposal({'claims':[payload['claim']],'unresolved':[]},body['context'],docs)
                index=next((i for i,c in enumerate(body['claims']) if c['claim_id']==payload['claim_id']),None)
                if index is None:raise CreditError('unknown_memo_claim','Claim absent')
                body['claims'][index]={'claim_id':fingerprint(payload['claim']),**payload['claim'],'review_state':'proposed','review_reason':None,'review_subject':None}
            elif action=='refresh_sources':
                if payload!={}:raise CreditError('invalid_refresh','Refresh carries no authority payload')
                body['source_binding']=self.source_binding(body['context'])
                for claim in body['claims']:claim.update(review_state='proposed',review_reason=None,review_subject=None)
                for q in body['open_items']:q.update(disposition=None,reason=None)
                q='Source inventory changed; inspect new evidence before using retained claims'
                if stale and not any(i['item_id']==fingerprint(q) for i in body['open_items']):body['open_items'].append({'item_id':fingerprint(q),'question':q,'disposition':None,'reason':None})
            else:raise CreditError('unknown_memo_action','Unsupported memo mutation')
            revision+=1;db.execute('UPDATE memos SET revision=? WHERE id=?',(revision,key));self.write_version(db,key,revision,body,action)
        return self.get(key)

    def history(self,key):
        with closing(self.store.connect()) as db:
            self.load(db,key);return [{'revision':r[0],**json.loads(r[1])} for r in db.execute('SELECT revision,data FROM memo_events WHERE memo_id=? ORDER BY id',(key,))]


def render_memo(view):
    import html
    body=view['body'];lines=['# '+html.escape(body['title']),'',f"Status: {view['status']}; revision {view['revision']}. Human/domain validation pending.",
        'Local operator review does not establish operative contract validity or legal compliance.','',f"Cutoff: {body['as_of']} ({body['mode']}).",'']
    for c in body['claims']:
        lines+=['## '+html.escape(c['text']),f"Claim review: {c['review_state']}",'']
        for label in ['evidence','contrary_evidence']:
            for e in c[label]:lines += [label+': '+e['document_id'],html.escape(e['quote']),'']
        for ref in c['calculation_refs']:
            result=view['calculations'][fingerprint(ref)]
            if ref['kind']=='published' and result['published_periods']:
                lines += ['Developer transcription of Exhibit 99.2, page 18. USD millions.',
                          'Covenant compliance and headroom remain uncomputed.', '']
                for period in result['published_periods']:
                    lines += [f"**{period['period']} · {period['display']}×**",
                              f"Net debt {period['net_debt_millions']} · Adjusted denominator {period['adjusted_denominator_millions']}", '']
                lines += ['Source '+period['source_url'], 'Calculation '+ref['id'], '']
                continue
            lines += ['Server calculation '+ref['id']+': '+result['status'],canonical({'value':result['value'],'published_periods':result['published_periods']}),'']
    lines+=['## Open investigations','']
    for q in body['open_items']:lines += ['- '+html.escape(q['question'])+' — '+str(q['disposition'] or 'unresolved')+': '+html.escape(q['reason'] or '')]
    return '\n'.join(lines)+'\n'
