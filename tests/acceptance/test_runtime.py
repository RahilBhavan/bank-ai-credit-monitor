"""Credit-owned local counterpart stub, not sibling/runtime acceptance."""
from copy import deepcopy
import test_memo
from test_formula_dependencies import ImpactFixture
from credit_monitor.runtime_contract import passive_import,validate_import,LocalRuntimeStub
from credit_monitor.evidence import CreditError
class Runtime(ImpactFixture):
    make=test_memo.Memos.make
    review=test_memo.Memos.review
    # Reuse fixture helpers without duplicating parent test cases in discovery.
    def test_passive_import_has_no_authority_and_direct_execute_denied(self):
        v=self.make();packet=passive_import(self.store,v['memo_id']);validate_import(packet)
        runtime=LocalRuntimeStub(self.root/'runtime.sqlite')
        with self.assertRaises(CreditError):runtime.execute(packet,'operator','k',100)
        bad=deepcopy(packet);bad['approval']={'actor':'expert'}
        with self.assertRaises(CreditError):validate_import(bad)
        bad=deepcopy(packet);bad['schema_version']='credit-review.v0.1'
        with self.assertRaises(CreditError):validate_import(bad)
    def test_local_ids_acl_expiry_revocation_and_unknown_reconciliation(self):
        v=self.make(False);p=passive_import(self.store,v['memo_id']);r=LocalRuntimeStub(self.root/'runtime.sqlite');case=r.ingest(p,'local-op');proposal=r.propose(case['case_id'],'local-op')
        self.assertNotEqual(case['case_id'],p['source_case_ref']);self.assertEqual(r.ingest(p,'local-op'),case)
        with self.assertRaises(CreditError):r.approve(proposal['proposal_id'],'foreign',200)
        r.approve(proposal['proposal_id'],'local-op',200)
        with self.assertRaises(CreditError):r.execute(proposal,'local-op','expired',201)
        r.revoke(proposal['proposal_id'],'local-op')
        with self.assertRaises(CreditError):r.execute(proposal,'local-op','revoked',100)
        r.approve(proposal['proposal_id'],'local-op',300)
        with self.assertRaises(CreditError) as caught:r.execute(proposal,'local-op','timeout',100,lose_reply=True)
        self.assertEqual(caught.exception.code,'unknown_outcome');receipt=r.reconcile('timeout','local-op');self.assertEqual(receipt['effect'],'local_stub_note_only')
        self.assertEqual(r.execute(proposal,'local-op','timeout',100),receipt)
    def test_changed_review_invalidates_runtime_and_source_bytes_tamper(self):
        v=self.make(False);r=LocalRuntimeStub(self.root/'runtime.sqlite');p=passive_import(self.store,v['memo_id']);case=r.ingest(p,'op');proposal=r.propose(case['case_id'],'op');r.approve(proposal['proposal_id'],'op',300)
        v=self.review(v);new=passive_import(self.store,v['memo_id']);self.assertNotEqual(new['review_binding'],p['review_binding']);r.ingest(new,'op')
        with self.assertRaises(CreditError):r.execute(proposal,'op','stale',100)
        bad=deepcopy(new);bad['sources'][0]['bytes_b64']='Zm9yZ2Vk'
        with self.assertRaises(CreditError):validate_import(bad)
    def test_nested_authority_stale_and_unsupported_denied(self):
        v=self.make();p=passive_import(self.store,v['memo_id']);bad=deepcopy(p);bad['sources'][0]['manifest']['approval_state']='approved'
        with self.assertRaises(CreditError):validate_import(bad)
        r=LocalRuntimeStub(self.root/'runtime.sqlite');bad=deepcopy(p);bad['source_current']=False;case=r.ingest(bad,'op')
        with self.assertRaises(CreditError):r.propose(case['case_id'],'op')
        bad=deepcopy(p);bad['formula_refs'][0]['availability']='uncomputed';case=r.ingest(bad,'op')
        with self.assertRaises(CreditError):r.propose(case['case_id'],'op')
