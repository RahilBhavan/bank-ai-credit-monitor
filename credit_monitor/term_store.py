"""Transactional term revisions, local operator decisions and calculation lineage."""
from contextlib import closing
from datetime import date
import json
import os
from .evidence import CreditError, canonical, eligible, fingerprint, now, timestamp
from .terms import definition_issues, evaluate, uncomputed, validate_proposal


def local_subject():
    return 'osuid:' + str(os.getuid())


class TermService:
    def __init__(self, store, role='local_operator'):
        self.store = store
        if role not in {'local_operator', 'proposal_only'}:
            raise CreditError('invalid_role', 'Unknown local capability')
        self.role = role
        with closing(store.connect()) as db:
            db.executescript('''
                CREATE TABLE IF NOT EXISTS term_families(
                    id TEXT PRIMARY KEY, revision INTEGER NOT NULL, active_id TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS term_versions(
                    id TEXT PRIMARY KEY, family_id TEXT NOT NULL REFERENCES term_families(id),
                    sequence INTEGER NOT NULL, proposal_hash TEXT NOT NULL, created_at TEXT NOT NULL,
                    source_binding TEXT NOT NULL, data TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS term_decisions(
                    id INTEGER PRIMARY KEY, version_id TEXT NOT NULL REFERENCES term_versions(id),
                    data TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS term_requests(
                    subject TEXT NOT NULL, action TEXT NOT NULL, resource TEXT NOT NULL,
                    request_key TEXT NOT NULL, payload_hash TEXT NOT NULL, response TEXT NOT NULL,
                    PRIMARY KEY(subject,action,resource,request_key));
                CREATE TABLE IF NOT EXISTS contract_calculations(
                    id TEXT PRIMARY KEY, version_id TEXT NOT NULL REFERENCES term_versions(id),
                    recorded_at TEXT NOT NULL, data TEXT NOT NULL);
            ''')

    def documents(self, db, proposal):
        rows = db.execute('SELECT data FROM documents WHERE cik=? ORDER BY accession,filename,id',
                          (proposal['issuer_id'],)).fetchall()
        docs = [json.loads(r[0]) for r in rows]
        docs = [d for d in docs if d['family_id'] == proposal['family_id']]
        for doc in docs:
            self.store.blob(doc['sha256'])
            self.store.blob(doc['text_sha256'])
        return docs

    def source_issues(self, proposal, docs):
        issues = []
        sources = {d['document_id']:d for d in docs}
        if set(proposal['source_document_ids']) != set(sources):
            issues.append('incomplete_or_changed_family_source_inventory')
        accession_set = {d['accession'] for d in docs}
        for doc in docs:
            if doc['source_kind'] != proposal['source_kind']:
                issues.append('mixed_source_origins')
            if doc['ingest_status'] != 'ready' or doc['coverage'] != 'complete_document':
                issues.append('source_coverage_incomplete:' + doc['document_id'])
            if set(doc['predecessors'])-accession_set:
                issues.append('missing_predecessor:' + doc['document_id'])
        fields = [t['evidence'] for t in proposal['terms']] + [t['evidence'] for t in proposal['thresholds']] + [t['evidence'] for t in proposal['exceptions']]
        for field in fields:
            for span in field:
                doc = sources.get(span['document_id'])
                if not doc or doc['document_id'] not in proposal['source_document_ids']:
                    issues.append('missing_span_document:' + span['document_id'])
                    continue
                text = self.store.text(doc)
                if span['text_sha256'] != doc['text_sha256'] or text[span['start_char']:span['end_char']] != span['quote']:
                    raise CreditError('invalid_source_span', 'Term/threshold/exception quote does not match pinned source')
                if '~~' in span['quote'] and not any('~~' not in s['quote'] for s in field):
                    issues.append('redline_interpretation_requires_current_context')
        return issues

    def binding(self, proposal, docs):
        return fingerprint({'proposal':proposal,'documents':docs})

    def request(self, db, action, resource, key, payload):
        if not isinstance(key,str) or not 1 <= len(key) <= 150 or any(ord(c)<32 for c in key):
            raise CreditError('invalid_idempotency_key', 'Expected bounded idempotency key')
        hashed = fingerprint(payload)
        old = db.execute('SELECT payload_hash,response FROM term_requests WHERE subject=? AND action=? AND resource=? AND request_key=?',
                         (local_subject(),action,resource,key)).fetchone()
        if old:
            if old[0] != hashed:
                raise CreditError('idempotency_conflict', 'Same key has a changed canonical payload')
            return json.loads(old[1])
        return None

    def record_request(self, db, action, resource, key, payload, response):
        db.execute('INSERT INTO term_requests VALUES (?,?,?,?,?,?)',
                   (local_subject(),action,resource,key,fingerprint(payload),canonical(response)))

    def event(self, db, kind, version_id, payload):
        db.execute('INSERT INTO events(kind,resource_id,recorded_at,data) VALUES (?,?,?,?)',
                   (kind,version_id,now(),canonical(payload)))

    def load(self, db, version_id):
        row = db.execute('SELECT family_id,sequence,proposal_hash,created_at,source_binding,data FROM term_versions WHERE id=?',(version_id,)).fetchone()
        if not row:
            raise CreditError('term_version_not_found', 'No local term version')
        return {'version_id':version_id,'family_key':row[0],'sequence':row[1],'proposal_hash':row[2],
                'created_at':row[3],'source_binding':row[4],'proposal':json.loads(row[5])}

    def decision(self, db, version_id):
        row = db.execute('SELECT id,data FROM term_decisions WHERE version_id=? ORDER BY id DESC LIMIT 1',(version_id,)).fetchone()
        return None if not row else {'decision_id':row[0],**json.loads(row[1])}

    def view(self, db, version_id):
        version = self.load(db,version_id)
        revision, active = db.execute('SELECT revision,active_id FROM term_families WHERE id=?',(version['family_key'],)).fetchone()
        proposal = version['proposal']
        docs = self.documents(db,proposal)
        decision = self.decision(db,version_id)
        current = active == version_id and self.binding(proposal,docs) == version['source_binding']
        issues = definition_issues(proposal)+self.source_issues(proposal,docs)
        state = 'proposed' if not issues else 'needs_review'
        if decision:
            state = 'approved' if decision['decision']=='approve' else 'rejected'
        if not current:
            state = 'superseded' if active != version_id else 'stale_source_binding'
        return {**version,'revision':revision,'approval_state':state,'is_current':current,
                'issues':sorted(set(issues)),'decision':decision,
                'review_provenance':'Local operator assertions; qualifications are not authenticated'}

    def get(self, version_id):
        with closing(self.store.connect()) as db:
            return self.view(db,version_id)

    def propose(self, proposal, expected_revision, key):
        proposal = validate_proposal(proposal)
        if type(expected_revision) is not int or expected_revision<0:
            raise CreditError('invalid_revision','Expected nonnegative revision')
        family = fingerprint([proposal['issuer_id'],proposal['family_id'],proposal['facility_id']])
        payload = {'proposal':proposal,'expected_revision':expected_revision}
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            replay = self.request(db,'propose',family,key,payload)
            if replay:
                return self.view(db,replay['version_id'])
            row = db.execute('SELECT revision,active_id FROM term_families WHERE id=?',(family,)).fetchone()
            revision = row[0] if row else 0
            if revision != expected_revision:
                raise CreditError('revision_conflict','Reload the family revision before proposing')
            docs = self.documents(db,proposal)
            self.source_issues(proposal,docs)  # Reject fabricated locators before any mutation.
            sequence = db.execute('SELECT count(*) FROM term_versions WHERE family_id=?',(family,)).fetchone()[0]+1
            hashed = fingerprint(proposal)
            version_id = fingerprint([family,sequence,hashed])
            if row:
                db.execute('UPDATE term_families SET revision=?,active_id=? WHERE id=?',(revision+1,version_id,family))
            else:
                db.execute('INSERT INTO term_families VALUES (?,?,?)',(family,revision+1,version_id))
            db.execute('INSERT INTO term_versions VALUES (?,?,?,?,?,?,?)',
                       (version_id,family,sequence,hashed,now(),self.binding(proposal,docs),canonical(proposal)))
            self.event(db,'term_proposed',version_id,{'subject':local_subject(),'producer_role':self.role,'prior_active_id':row[1] if row else None,'revision':revision+1})
            self.record_request(db,'propose',family,key,payload,{'version_id':version_id})
            return self.view(db,version_id)

    def decide(self, version_id, proposal_hash, expected_revision, decision, scope, reason, key, attestations=False):
        if self.role != 'local_operator':
            raise CreditError('approval_denied','Proposal-only capability cannot record approval/rejection')
        if decision not in {'approve','reject'} or scope not in {'synthetic_test','human_review'}:
            raise CreditError('invalid_decision','Unknown decision/scope')
        if type(expected_revision) is not int or not isinstance(reason,str) or not 1 <= len(reason.strip()) <= 1000 or type(attestations) is not bool:
            raise CreditError('invalid_decision','Revision, bounded reason and explicit attestation required')
        payload = {'version_id':version_id,'proposal_hash':proposal_hash,'expected_revision':expected_revision,
                   'decision':decision,'scope':scope,'reason':reason,'attestations':attestations}
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            replay = self.request(db,'decide',version_id,key,payload)
            if replay:
                return self.view(db,version_id)
            view = self.view(db,version_id)
            if view['revision'] != expected_revision:
                raise CreditError('revision_conflict','Stale review revision')
            if proposal_hash != view['proposal_hash'] or not view['is_current']:
                raise CreditError('stale_approval','Exact current proposal/source binding required')
            expected_scope = 'synthetic_test' if view['proposal']['source_kind']=='synthetic' else 'human_review'
            if scope != expected_scope:
                raise CreditError('review_scope_mismatch','Synthetic and real-source review records cannot be substituted')
            if decision == 'approve':
                if not attestations:
                    raise CreditError('attestation_required','Explicit applicability/definitions/inputs/exceptions review attestation required')
                if view['issues']:
                    raise CreditError('incomplete_term_closure','Resolve source/definition/exception issues before approval: '+', '.join(view['issues']))
            record = {'decision':decision,'scope':scope,'subject':local_subject(),'reason':reason,
                      'recorded_at':now(),'source_binding':view['source_binding'],'attestations':attestations,
                      'qualification_status':'synthetic_test_only' if scope=='synthetic_test' else 'operator_attested_not_authenticated'}
            db.execute('INSERT INTO term_decisions(version_id,data) VALUES (?,?)',(version_id,canonical(record)))
            db.execute('UPDATE term_families SET revision=revision+1 WHERE id=?',(view['family_key'],))
            self.event(db,'term_'+decision,version_id,record)
            self.record_request(db,'decide',version_id,key,payload,{'version_id':version_id})
            return self.view(db,version_id)

    def calculate(self, version_id, testing_date, cutoff, mode):
        cutoff_time=timestamp(cutoff)
        try:
            date.fromisoformat(testing_date)
        except (ValueError,TypeError):
            raise CreditError('invalid_testing_date','Expected ISO date')
        if mode not in {'source_available','system_known'}:
            raise CreditError('invalid_mode','Expected source_available or system_known')
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')  # Source imports/approval edits cannot race the committed calculation.
            view=self.view(db,version_id)
            proposal=view['proposal'];decision=view['decision']
            issues=list(view['issues'])
            if not view['is_current']:
                issues.append('stale_approval')
            if not decision or decision['decision']!='approve':
                issues.append('approved_term_version_required')
            elif decision['source_binding']!=view['source_binding']:
                issues.append('stale_approval')
            docs=self.documents(db,proposal)
            for doc in docs:
                ok,reason=eligible(doc,cutoff_time,mode)
                if not ok:
                    issues.append(reason+':'+doc['document_id'])
            if mode=='system_known':
                if timestamp(view['created_at'])>cutoff_time or (decision and timestamp(decision['recorded_at'])>cutoff_time):
                    issues.append('approval_or_proposal_after_cutoff')
            result=uncomputed(issues) if issues else evaluate(proposal,testing_date)
            result.update(version_id=version_id,proposal_hash=view['proposal_hash'],source_binding=view['source_binding'],
                          approval_decision_id=decision['decision_id'] if decision else None,
                          testing_date=testing_date,cutoff=cutoff_time.isoformat(),mode=mode,
                          source_kind=proposal['source_kind'],human_validation=('operator_attested_not_independently_validated' if proposal['source_kind']=='real_source' and decision and decision['decision']=='approve' else 'pending'))
            calculation_id=fingerprint(result)
            db.execute('INSERT OR IGNORE INTO contract_calculations VALUES (?,?,?,?)',(calculation_id,version_id,now(),canonical(result)))
            return {'calculation_id':calculation_id,**result}

    def history(self, version_id):
        with closing(self.store.connect()) as db:
            version=self.load(db,version_id)
            versions=db.execute('SELECT id FROM term_versions WHERE family_id=? ORDER BY sequence',(version['family_key'],)).fetchall()
            return {'family_key':version['family_key'],'versions':[self.view(db,r[0]) for r in versions],
                    'decisions':[{'decision_id':r[0],'version_id':r[1],**json.loads(r[2])} for r in db.execute('SELECT id,version_id,data FROM term_decisions WHERE version_id IN (SELECT id FROM term_versions WHERE family_id=?) ORDER BY id',(version['family_key'],))]}

    def calculation(self, calculation_id):
        with closing(self.store.connect()) as db:
            row=db.execute('SELECT version_id,recorded_at,data FROM contract_calculations WHERE id=?',(calculation_id,)).fetchone()
            if not row:
                raise CreditError('calculation_not_found','No local calculation')
            view=self.view(db,row[0]);result=json.loads(row[2])
            valid=view['is_current'] and view['approval_state']=='approved' and view['decision']['decision_id']==result['approval_decision_id']
            return {'calculation_id':calculation_id,'recorded_at':row[1],'recorded_result':result,
                    'current_validity':'current' if valid else 'stale_or_unapproved','notice':'Historical result retained; current eligibility checked separately'}
