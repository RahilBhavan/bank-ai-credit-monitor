"""Commit/reveal/run-once provenance ledger. Local attestations cannot create independent evidence."""
from contextlib import closing
import argparse,json,re,sqlite3
from pathlib import Path
from .evidence import CreditError,canonical,fingerprint,now,read_json
from .evaluation import require,validate_split
EXPOSED={'0001825155','0000923796','0000320193'}
def digest(value):require(isinstance(value,str) and re.fullmatch('[a-f0-9]{64}',value),'invalid_commitment','SHA256 required')
class CohortProtocol:
    def __init__(self,path):
        self.path=Path(path);self.path.parent.mkdir(parents=True,exist_ok=True)
        with closing(self.db()) as db:db.executescript('CREATE TABLE IF NOT EXISTS cohorts(id TEXT PRIMARY KEY,data TEXT NOT NULL);CREATE TABLE IF NOT EXISTS cohort_events(sequence INTEGER PRIMARY KEY,cohort_id TEXT NOT NULL,data TEXT NOT NULL);')
    def db(self):return sqlite3.connect(self.path,timeout=10)
    def get(self,key):
        with closing(self.db()) as db:row=db.execute('SELECT data FROM cohorts WHERE id=?',(key,)).fetchone()
        require(bool(row),'unknown_cohort','Unknown plan');return json.loads(row[0])
    def save(self,db,key,value,event):
        db.execute('INSERT INTO cohorts VALUES(?,?) ON CONFLICT(id) DO UPDATE SET data=excluded.data',(key,canonical(value)))
        db.execute('INSERT INTO cohort_events(cohort_id,data) VALUES(?,?)',(key,canonical({'at':now(),'event':event,'state_hash':fingerprint(value)})))
    def plan(self,rules):
        require(set(rules)=={'schema_version','include','exclude','minimum_issuers','minimum_families','minimum_periods','retain_incomplete_negatives','builder_ids','custodian','custodian_receipt'} and rules['schema_version']=='sealed-ratio-cohort.v1','invalid_cohort_plan','Closed pre-search protocol required')
        require(rules['include'] and EXPOSED<=set(rules['exclude']) and rules['minimum_issuers']>=12 and rules['minimum_families']>=3 and rules['minimum_periods']>=2 and rules['retain_incomplete_negatives'] is True,'weakened_coverage','Retain proposed floor/exclusions and incomplete negatives')
        require(rules['custodian'] is None or (rules['custodian'] not in rules['builder_ids'] and rules['custodian'] not in {'model','agent','builder'} and rules['custodian_receipt']),'invalid_custodian','Independent custodian attestation required')
        key=fingerprint(rules)
        with closing(self.db()) as db,db:
            db.execute('BEGIN IMMEDIATE');old=db.execute('SELECT data FROM cohorts WHERE id=?',(key,)).fetchone()
            if old:return json.loads(old[0])
            state={'id':key,'stage':'planned','rules':rules,'locked_at':now(),'evidence_tier':'external_custodian_attestation_unverified' if rules['custodian'] else 'developer_evaluated_only','human_validation':'pending'};self.save(db,key,state,'pre_search_rules_locked')
        return state
    def transition(self,key,stage,change,event):
        with closing(self.db()) as db,db:
            db.execute('BEGIN IMMEDIATE');row=db.execute('SELECT data FROM cohorts WHERE id=?',(key,)).fetchone();require(bool(row),'unknown_cohort','Unknown plan');state=json.loads(row[0]);require(state['stage']==stage,'cohort_state_conflict','State transition already consumed or out of order');change(state);self.save(db,key,state,event)
        return state
    def commit(self,key,case_hash,formula_hash,prompt_hash,receipt):
        for h in [case_hash,formula_hash,prompt_hash]:digest(h)
        require(isinstance(receipt,str) and receipt,'missing_commit_receipt','Pre-reveal commitment receipt required')
        def change(s):s.update(stage='committed',commitment={'case_hash':case_hash,'formula_hash':formula_hash,'prompt_hash':prompt_hash,'receipt':receipt,'at':now()})
        return self.transition(key,'planned',change,'formula_prompt_oracle_commitment')
    def reveal(self,key,cases,receipt):
        require(isinstance(receipt,str) and receipt,'missing_reveal_receipt','Custodian/developer exposure receipt required')
        def change(s):
            require(fingerprint(cases)==s['commitment']['case_hash'],'cohort_commitment_mismatch','Revealed manifest differs from frozen commitment')
            required={'id','issuer','family','period','split','exposed','source_hash','oracle_hash','target','complete','label_origin'}
            for c in cases:
                require(set(c)==required and c['issuer'] not in set(s['rules']['exclude']) and c['exposed'] is False and c['target']=='published_reconstruction' and type(c['complete']) is bool and c['label_origin']=='external_dataset_or_custodian','cohort_contamination','Only previously unexposed externally labelled published reconstruction targets eligible')
                for h in ['source_hash','oracle_hash']:digest(c[h])
            validate_split({'schema_version':'evaluation-cases.v1','cases':[{k:c[k] for k in ['id','issuer','family','split','exposed']} for c in cases]})
            issuers={c['issuer'] for c in cases};families={c['family'] for c in cases};periods={i:{c['period'] for c in cases if c['issuer']==i} for i in issuers};missing=[]
            if len(issuers)<s['rules']['minimum_issuers']:missing.append('issuer_floor')
            if len(families)<s['rules']['minimum_families']:missing.append('family_floor')
            if not issuers or any(len(p)<s['rules']['minimum_periods'] for p in periods.values()):missing.append('period_floor')
            if not any(not c['complete'] for c in cases):missing.append('incomplete_negative')
            s.update(stage='revealed',cases=cases,coverage={'issuers':len(issuers),'families':len(families),'periods_per_issuer':{i:len(p) for i,p in periods.items()},'missing':missing,'power_claim':False},exposure={'receipt':receipt,'at':now(),'all_cases_now_exposed':True})
        return self.transition(key,'committed',change,'inputs_revealed_no_retuning')
    def record_run(self,key,result_hash,receipt):
        digest(result_hash);require(isinstance(receipt,str) and receipt,'missing_run_receipt','Actual evaluator receipt required')
        def change(s):s.update(stage='evaluated',status='recorded_once',result_hash=result_hash,run_receipt=receipt,run_at=now(),quality_claim='none; verify external custodian, labels and evaluator independently')
        return self.transition(key,'revealed',change,'single_evaluation_recorded')
    def history(self,key):
        self.get(key)
        with closing(self.db()) as db:return [json.loads(r[0]) for r in db.execute('SELECT data FROM cohort_events WHERE cohort_id=? ORDER BY sequence',(key,))]
def main():
    p=argparse.ArgumentParser();p.add_argument('--ledger',type=Path,required=True);p.add_argument('operation',choices=['plan','commit','reveal','record-run','get','history']);p.add_argument('packet',type=Path);a=p.parse_args();v=read_json(a.packet);s=CohortProtocol(a.ledger)
    try:
        r={'plan':lambda:s.plan(v),'commit':lambda:s.commit(v['id'],v['case_hash'],v['formula_hash'],v['prompt_hash'],v['receipt']),'reveal':lambda:s.reveal(v['id'],v['cases'],v['receipt']),'record-run':lambda:s.record_run(v['id'],v['result_hash'],v['receipt']),'get':lambda:s.get(v['id']),'history':lambda:s.history(v['id'])}[a.operation]();print(canonical(r))
    except CreditError as e:print(canonical({'error':e.code,'message':str(e)}));raise SystemExit(2)
if __name__=='__main__':main()
