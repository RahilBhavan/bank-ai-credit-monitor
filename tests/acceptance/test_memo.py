"""Local claim review/replay. Builder-created synthetic inputs, never domain approval."""
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from test_formula_dependencies import ImpactFixture,CUTOFF,DAY
from credit_monitor.model_boundary import ProposalService,ReplayBackend
from credit_monitor.memo import MemoService
from credit_monitor.memo_export import export_memo,verify_memo
from credit_monitor.evidence import CreditError,canonical,fingerprint

class Memos(ImpactFixture):
    def make(self,with_calculation=True):
        calc=self.terms.calculate(self.version['version_id'],DAY,CUTOFF,'source_available')
        ref={'kind':'contract','id':calc['calculation_id']}
        ctx={'schema_version':'model-context.v1','issuer_id':self.proposal['issuer_id'],'document_ids':self.proposal['source_document_ids'],
             'calculation_refs':[ref] if with_calculation else [],'family_id':self.proposal['family_id'],'facility_id':self.proposal['facility_id'],'request':'Review sources','max_steps':3}
        claim={'text':'Review defined funded debt','kind':'observation','evidence':self.proposal['terms'][0]['evidence'],'contrary_evidence':[], 'calculation_refs':ctx['calculation_refs']}
        run=ProposalService(self.store).run(ctx,ReplayBackend([{'type':'proposal','proposal':{'claims':[claim],'unresolved':['Semantic review pending']}}]))
        self.service=MemoService(self.store)
        return self.service.from_run(run['run_id'],CUTOFF,'source_available')
    def review(self,v):
        return self.service.change(v['memo_id'],v['revision'],'review_claim',{'claim_id':v['body']['claims'][0]['claim_id'],'decision':'approved','reason':'Synthetic local test review'})
    def test_review_history_reopen_and_edit_resets(self):
        v=self.make();self.assertEqual(v['status'],'draft');v=self.review(v)
        for item in v['body']['open_items']:
            v=self.service.change(v['memo_id'],v['revision'],'dispose_unknown',{'item_id':item['item_id'],'disposition':'acknowledge_unknown','reason':'Retain pending expertise'})
        self.assertEqual(v['status'],'reviewed');self.assertEqual(MemoService(self.store).get(v['memo_id']),v)
        c=v['body']['claims'][0];changed={k:c[k] for k in ['text','kind','evidence','contrary_evidence','calculation_refs']};changed['text']='Inspect the debt definition'
        v=self.service.change(v['memo_id'],v['revision'],'edit_claim',{'claim_id':c['claim_id'],'claim':changed})
        self.assertEqual(v['status'],'draft');self.assertEqual(len(self.service.history(v['memo_id'])),v['revision']+1)
        self.assertEqual(self.service.get(v['memo_id'],0)['body']['claims'][0]['text'],'Review defined funded debt')
    def test_concurrent_review_one_conflict(self):
        v=self.make(False)
        def attempt(_):
            try:return self.review(v)['revision']
            except CreditError as e:return e.code
        with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(attempt,range(2)))
        self.assertCountEqual(results,[1,'revision_conflict'])
    def test_invalid_edits_and_partial_output(self):
        v=self.make();c=v['body']['claims'][0];changed={k:c[k] for k in ['text','kind','evidence','contrary_evidence','calculation_refs']};changed['text']='Ratio is 9'
        with self.assertRaises(CreditError):self.service.change(v['memo_id'],0,'edit_claim',{'claim_id':c['claim_id'],'claim':changed})
        ctx=v['body']['context'];run=ProposalService(self.store).run(ctx,ReplayBackend([{'type':'provider_error'}]))
        with self.assertRaises(CreditError):self.service.from_run(run['run_id'],CUTOFF,'source_available')
        self.assertEqual(self.service.get(v['memo_id'])['revision'],0)
    def test_changed_source_stales_and_refresh_resets_review(self):
        v=self.review(self.make());self.amendment(deepcopy(self.proposal))
        self.assertEqual(self.service.get(v['memo_id'])['status'],'stale')
        with self.assertRaises(CreditError):self.review(v)
        v=self.service.change(v['memo_id'],v['revision'],'refresh_sources',{})
        self.assertEqual(v['body']['claims'][0]['review_state'],'proposed');self.assertEqual(v['status'],'stale')
        self.assertTrue(any('inventory changed' in q['question'] for q in v['body']['open_items']))
    def rewrite(self,out,packet):
        (out/'memo.json').write_text(canonical(packet)+'\n');m=json.loads((out/'manifest.json').read_text());m['files']['memo.json']=sha256((out/'memo.json').read_bytes()).hexdigest();(out/'manifest.json').write_text(canonical(m))
    def test_offline_arithmetic_and_tamper_denial(self):
        v=self.review(self.make());out=self.root/'bundle';export_memo(self.store,v['memo_id'],out)
        self.assertEqual(verify_memo(out)['calculation_receipts'],1)
        packet=json.loads((out/'memo.json').read_text());display=next(iter(packet['view']['calculations'].values()));display['value']['display_2dp']='99.00';self.rewrite(out,packet)
        with self.assertRaises(CreditError):verify_memo(out)
    def test_rehashed_source_path_attack_denied(self):
        v=self.make(False);out=self.root/'bundle';export_memo(self.store,v['memo_id'],out)
        packet=json.loads((out/'memo.json').read_text());packet['documents'][0]['sha256']='../../outside';self.rewrite(out,packet)
        with self.assertRaises(CreditError):verify_memo(out)
