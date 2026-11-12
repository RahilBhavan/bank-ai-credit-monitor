"""Passive credit evidence adapter and credit-owned local runtime counterpart test stub."""
from contextlib import closing
from hashlib import sha256
import argparse,base64,binascii,json,re,secrets,sqlite3
from pathlib import Path
from .evidence import CreditError,canonical,fingerprint,normalize,read_json,timestamp
from .evaluation import require
from .memo import MemoService

SCHEMA='credit-evidence.import.v1'
def passive_import(store,key):
    v=MemoService(store).get(key);b=v['body'];docs=[d for d in store.documents(b['context']['issuer_id']) if d['family_id']==b['context']['family_id']]
    sources=[{'manifest':{k:v for k,v in d.items() if k!='approval_state'},'bytes_b64':base64.b64encode(store.blob(d['sha256'])).decode(),'text':store.text(d)} for d in docs]
    claims=[{k:c[k] for k in ['claim_id','text','kind','evidence','contrary_evidence','calculation_refs']} for c in b['claims']]
    result={'schema_version':SCHEMA,'source_case_ref':key,'issuer_id':b['context']['issuer_id'],'as_of':b['as_of'],'mode':b['mode'],'review_binding':fingerprint({'revision':v['revision'],'body_hash':v['body_hash']}),
      'sources':sources,'claims':claims,'formula_refs':[{'reference':c['reference'],'result_hash':fingerprint(c['record']),'availability':c['status']} for c in v['calculations'].values()], 'unresolved':[q['question'] for q in b['open_items']], 'source_current':v['status']!='stale'}
    validate_import(result);return result

def validate_import(p):
    required={'schema_version','source_case_ref','issuer_id','as_of','mode','review_binding','sources','claims','formula_refs','unresolved','source_current'}
    require(isinstance(p,dict) and set(p)==required and p['schema_version']==SCHEMA,'invalid_passive_import','Closed passive schema; no approval/identity/instructions or legacy action accepted')
    require(len(canonical(p).encode())<=16*1024*1024 and isinstance(p['sources'],list) and len(p['sources'])<=100 and isinstance(p['claims'],list) and len(p['claims'])<=30 and isinstance(p['formula_refs'],list) and len(p['formula_refs'])<=100 and isinstance(p['unresolved'],list) and len(p['unresolved'])<=100,'import_limit','Bounded import required')
    require(re.fullmatch(r'\d{10}',p['issuer_id']) and p['mode'] in {'source_available','system_known'} and type(p['source_current']) is bool,'invalid_import_scope','Explicit issuer, cutoff mode and validity required');timestamp(p['as_of'])
    for k in ['source_case_ref','review_binding']:require(re.fullmatch('[a-f0-9]{64}',p[k]),'invalid_import_hash','Opaque content reference required')
    require(all(isinstance(q,str) and 0<len(q)<=1000 for q in p['unresolved']),'invalid_unresolved','Bounded untrusted questions required')
    docs={}
    for source in p['sources']:
        require(set(source)=={'manifest','bytes_b64','text'},'invalid_source','Closed source packet required');d=source['manifest']
        require(set(d)=={'accession','availability_basis','available_upper_bound','captured_at','coverage','currency','document_id','effectiveness_status','event_date','family_id','filed_date','filename','ingest_status','issuer_id','issuer_name','metadata_origin','parse_issues','parser_version','predecessors','report_period','representation','role','sha256','source_kind','source_url','text_sha256'},'invalid_source_manifest','Closed source metadata contains no authority fields')
        require(d['issuer_id']==p['issuer_id'] and d['document_id'] not in docs,'invalid_import_scope','Unique same issuer source required')
        try:raw=base64.b64decode(source['bytes_b64'],validate=True)
        except (ValueError,binascii.Error):raise CreditError('source_bytes_invalid','Invalid source encoding')
        require(sha256(raw).hexdigest()==d['sha256'] and sha256(source['text'].encode()).hexdigest()==d['text_sha256'],'source_hash_mismatch','Immutable bytes/text differ')
        normalized,_=normalize(raw,d['representation']);require(normalized==source['text'],'source_parser_mismatch','Normalization differs');docs[d['document_id']]=source
    refs={}
    for r in p['formula_refs']:
        require(set(r)=={'reference','result_hash','availability'} and set(r['reference'])=={'kind','id'} and r['reference']['kind'] in {'contract','accounting','published'} and r['availability'] in {'computed','reproduced','uncomputed','unresolved','stale'},'invalid_formula_reference','Passive formula reference required')
        for h in [r['result_hash'],r['reference']['id']]:require(re.fullmatch('[a-f0-9]{64}',h),'invalid_formula_reference','Content hash required')
        require(fingerprint(r['reference']) not in refs,'duplicate_formula_ref','Unique references required');refs[fingerprint(r['reference'])]=r
    ids=set()
    for c in p['claims']:
        require(set(c)=={'claim_id','text','kind','evidence','contrary_evidence','calculation_refs'} and c['claim_id'] not in ids and c['kind'] in {'question','observation'} and isinstance(c['text'],str) and 0<len(c['text'])<=1500 and not re.search(r'\d',c['text']),'invalid_passive_claim','Atomic untrusted nonnumeric claim required');ids.add(c['claim_id'])
        unsigned={k:v for k,v in c.items() if k!='claim_id'};require(fingerprint(unsigned)==c['claim_id'],'claim_hash_mismatch','Atomic claim identity differs')
        require(all(isinstance(c[k],list) and len(c[k])<=20 for k in ['evidence','contrary_evidence','calculation_refs']),'import_limit','Bounded claim references required')
        for span in c['evidence']+c['contrary_evidence']:
            require(set(span)=={'document_id','text_sha256','start_char','end_char','quote'} and span['document_id'] in docs,'invalid_passive_span','Source-bound span required');s=docs[span['document_id']];a,b=span['start_char'],span['end_char']
            require(type(a) is int and type(b) is int and 0<=a<b<=len(s['text']) and b-a<=8000 and s['manifest']['text_sha256']==span['text_sha256'] and s['text'][a:b]==span['quote'],'invalid_passive_span','Exact source locator required')
        require(all(fingerprint(r) in refs for r in c['calculation_refs']),'missing_formula_reference','Every formula reference must be declared')
        require(c['kind']=='question' or c['evidence'] or c['calculation_refs'],'unsupported_claim','Observation needs evidence; entailment remains unverified')
    return {'status':'passive_schema_checked','hash':fingerprint(p),'trust':'untrusted_evidence_not_authority','human_validation':'pending'}

class LocalRuntimeStub:
    """Credit-owned sandbox ledger only; never connects to or implements sibling authority."""
    def __init__(self,path):
        self.path=Path(path);self.path.parent.mkdir(parents=True,exist_ok=True)
        with closing(self.db()) as db:db.executescript('CREATE TABLE IF NOT EXISTS cases(id TEXT PRIMARY KEY,owner TEXT,source_ref TEXT,data TEXT,UNIQUE(owner,source_ref));CREATE TABLE IF NOT EXISTS proposals(id TEXT PRIMARY KEY,case_id TEXT,data TEXT,expiry REAL,revoked INTEGER);CREATE TABLE IF NOT EXISTS effects(key TEXT PRIMARY KEY,owner TEXT,data TEXT);')
    def db(self):return sqlite3.connect(self.path,timeout=10)
    def case(self,db,key,subject):
        row=db.execute('SELECT owner,data FROM cases WHERE id=?',(key,)).fetchone();require(row and row[0]==subject,'runtime_acl_denied','Runtime-local subject lacks case access');return json.loads(row[1])
    def ingest(self,packet,subject):
        validate_import(packet);require(subject,'local_subject_required','Subject is assigned by runtime, never import')
        with closing(self.db()) as db,db:
            db.execute('BEGIN IMMEDIATE');row=db.execute('SELECT id,data FROM cases WHERE owner=? AND source_ref=?',(subject,packet['source_case_ref'])).fetchone();key=row[0] if row else secrets.token_hex(16)
            view={'case_id':key,'import_hash':fingerprint(packet),'packet':packet,'trust':'untrusted_evidence_not_approval'}
            if row and json.loads(row[1])['import_hash']!=view['import_hash']:db.execute('UPDATE proposals SET revoked=1 WHERE case_id=?',(key,))
            db.execute('INSERT INTO cases VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET data=excluded.data',(key,subject,packet['source_case_ref'],canonical(view)))
        return view
    def propose(self,case_id,subject):
        with closing(self.db()) as db,db:
            db.execute('BEGIN IMMEDIATE');c=self.case(db,case_id,subject);p=c['packet']
            require(p['source_current'] and all(r['availability'] not in {'stale','uncomputed','unresolved'} for r in p['formula_refs']),'runtime_ineligible_evidence','Stale/unsupported calculation cannot form executable sandbox proposal')
            proposal={'schema_version':'case-proposal.v2','proposal_id':secrets.token_hex(16),'case_id':case_id,'bound_import_hash':c['import_hash'],'operation':'local_stub_note_only'}
            db.execute('INSERT INTO proposals VALUES(?,?,?,NULL,0)',(proposal['proposal_id'],case_id,canonical(proposal)))
        return proposal
    def approve(self,key,subject,expires_at):
        require(type(expires_at) in {int,float} and 0<expires_at<1e12,'invalid_expiry','Explicit bounded expiry required')
        with closing(self.db()) as db,db:
            row=db.execute('SELECT case_id,data FROM proposals WHERE id=?',(key,)).fetchone();require(row,'unknown_proposal','Unknown runtime proposal');c=self.case(db,row[0],subject);p=json.loads(row[1]);require(c['import_hash']==p['bound_import_hash'],'stale_runtime_proposal','Import changed');db.execute('UPDATE proposals SET expiry=?,revoked=0 WHERE id=?',(expires_at,key))
    def revoke(self,key,subject):
        with closing(self.db()) as db,db:
            row=db.execute('SELECT case_id FROM proposals WHERE id=?',(key,)).fetchone();require(row,'unknown_proposal','Unknown proposal');self.case(db,row[0],subject);db.execute('UPDATE proposals SET revoked=1 WHERE id=?',(key,))
    def execute(self,payload,subject,key,at,lose_reply=False):
        require(isinstance(payload,dict) and set(payload)=={'schema_version','proposal_id','case_id','bound_import_hash','operation'} and payload['schema_version']=='case-proposal.v2' and payload['operation']=='local_stub_note_only','action_schema_denied','actions:execute requires runtime-local proposal, never passive import')
        with closing(self.db()) as db,db:
            db.execute('BEGIN IMMEDIATE');old=db.execute('SELECT owner,data FROM effects WHERE key=?',(key,)).fetchone()
            if old:
                require(old[0]==subject,'runtime_acl_denied','Idempotency key owned by another subject');receipt=json.loads(old[1]);require(receipt['proposal_hash']==fingerprint(payload),'idempotency_conflict','Key bound to different proposal');return receipt
            row=db.execute('SELECT case_id,data,expiry,revoked FROM proposals WHERE id=?',(payload['proposal_id'],)).fetchone();require(row,'unknown_proposal','Unknown proposal');c=self.case(db,row[0],subject)
            require(canonical(payload)==row[1] and c['import_hash']==payload['bound_import_hash'] and not row[3] and row[2] is not None and at<row[2],'runtime_authority_denied','Changed/stale/revoked/unapproved/expired proposal')
            receipt={'key':key,'proposal_hash':fingerprint(payload),'effect':'local_stub_note_only','outcome':'local_committed','real_runtime_outcome':'not_observed'};db.execute('INSERT INTO effects VALUES(?,?,?)',(key,subject,canonical(receipt)))
        if lose_reply:raise CreditError('unknown_outcome','Reply deliberately lost after local stub commit; reconcile, do not create new key')
        return receipt
    def reconcile(self,key,subject):
        with closing(self.db()) as db:row=db.execute('SELECT owner,data FROM effects WHERE key=?',(key,)).fetchone()
        if not row:return {'outcome':'unknown','real_runtime_outcome':'not_observed'}
        require(row[0]==subject,'runtime_acl_denied','Foreign receipt');return json.loads(row[1])
def main():
    p=argparse.ArgumentParser();p.add_argument('operation',choices=['export','verify']);p.add_argument('--store',type=Path,default=Path('artifacts/credit-data'));p.add_argument('--memo');p.add_argument('--packet',type=Path);p.add_argument('--out',type=Path);a=p.parse_args()
    try:
        if a.operation=='export':
            from .store import Store
            result=passive_import(Store(a.store),a.memo)
            require(a.out and not a.out.exists(),'fresh_output_required','Fresh output required');a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(canonical(result)+'\n');print(canonical({'status':'passive_exported','sha256':fingerprint(result),'human_validation':'pending'}))
        else:print(canonical(validate_import(read_json(a.packet,16*1024*1024))))
    except CreditError as e:print(canonical({'error':e.code,'message':str(e)}));raise SystemExit(2)
if __name__=='__main__':main()
