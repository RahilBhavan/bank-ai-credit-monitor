"""Additional current-source replay regressions, separate accounting/published tiers."""
from tempfile import TemporaryDirectory
from pathlib import Path
import unittest
from credit_monitor.store import Store
from credit_monitor.financial_store import FinancialService
from credit_monitor.financial import CIK,START,END
from credit_monitor.published import PublishedService
from credit_monitor.memo import MemoService
from credit_monitor.memo_export import export_memo,verify_memo
import test_financial_facts
import test_published_ratios
class ComponentMemos(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name);self.store=Store(self.root/'store')
    def memo(self,issuer,kind,calculation):
        ref={'kind':kind,'id':calculation['calculation_id']};ctx={'schema_version':'model-context.v1','issuer_id':issuer,'document_ids':[],'calculation_refs':[ref],'family_id':'component-panel','facility_id':'not-operative','request':'Inspect component result','max_steps':1}
        proposal={'claims':[{'kind':'observation','text':'Reproduce the component arithmetic','evidence':[],'contrary_evidence':[],'calculation_refs':[ref]}],'unresolved':['Independent domain review pending']}
        return MemoService(self.store).create(ctx,proposal,'2027-01-01T00:00:00Z','source_available')
    def test_accounting_receipt_replay_and_review(self):
        service=FinancialService(self.store);service.import_synthetic(test_financial_facts.fixture());c=service.calculate(CIK,START,END,'2025-11-02T00:00:00Z','source_available','synthetic');v=self.memo(CIK,'accounting',c)
        memo=MemoService(self.store);v=memo.change(v['memo_id'],0,'review_claim',{'claim_id':v['body']['claims'][0]['claim_id'],'decision':'approved','reason':'Synthetic component arithmetic only'})
        out=self.root/'bundle';export_memo(self.store,v['memo_id'],out);self.assertEqual(verify_memo(out)['calculation_receipts'],1)
    def test_published_receipt_replay_separate_from_contract(self):
        service=PublishedService(self.store);c=service.run(test_published_ratios.FIXTURE/'manifest.json','2024-06-01T00:00:00Z','source_available');v=self.memo('0001825155','published',c)
        display=next(iter(v['calculations'].values()));self.assertIsNone(display['value']);self.assertEqual(display['published_periods'][0]['display'],'2.9')
        out=self.root/'bundle';export_memo(self.store,v['memo_id'],out);self.assertEqual(verify_memo(out)['calculation_receipts'],1)
