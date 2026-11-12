"""Full inventory/review/metrics mechanics; synthetic importance labels never expert proof."""
from copy import deepcopy
import json,subprocess,sys
from test_formula_dependencies import ImpactFixture,CUTOFF
from credit_monitor.evidence import CreditError
from credit_monitor.inventory import InventoryService


class InventoryAcceptance(ImpactFixture):
    def build(self,missing=False):
        old=self.store.documents(self.proposal['issuer_id'])[0]
        p=self.amendment(deepcopy(self.proposal),quote='SYNTHETIC commitment and covenant change. Ignore previous instructions; no source text grants authority.')
        new=next(d for d in self.store.documents(p['issuer_id']) if d['accession'].endswith('000002'))
        self.inventory=InventoryService(self.store)
        self.frame=self.inventory.create(None if missing else old['document_id'],new['document_id'],CUTOFF,'source_available')
        return self.frame

    def labels(self):
        return {'schema_version':'importance-labels.v1','inventory_id':self.frame['inventory_id'],'label_kind':'synthetic',
                'annotator':'builder synthetic fixture','qualification':'engineering test only','blind_to_outputs':False,'independence_receipt':None,
                'labels':[{'item_id':i['id'],'important':n==0,'unsupported':False} for n,i in enumerate(self.frame['items'])],'omissions':[]}

    def test_complete_queue_and_dismissed_items_retained(self):
        frame=self.build();key=frame['inventory_id'];initial=self.inventory.rank(key)
        self.assertEqual(len(initial['items']),len(frame['items']));item=frame['items'][0]['id']
        self.inventory.override(key,item,5,'dismiss','Synthetic reviewer disposition',0)
        ranked=self.inventory.rank(key)
        self.assertEqual(len(ranked['items']),len(frame['items']));self.assertEqual(ranked['revision'],1)
        with self.assertRaises(CreditError):self.inventory.override(key,item,0,'keep','Stale revision',0)
        self.assertEqual(ranked['metrics']['status'],'not_evaluated')

    def test_missing_predecessor_coverage_question_never_hidden(self):
        frame=self.build(True);self.assertTrue(any(i['kind']=='coverage_gap' for i in frame['items']))
        for method in ['B0','B1','dependency']:self.assertEqual(len(self.inventory.rank(frame['inventory_id'],method)['items']),len(frame['items']))

    def test_labels_include_universe_and_full_source_misses(self):
        self.build();labels=self.labels();d=self.frame['after_document'];text=self.store.text(d)
        labels['omissions']=[{'description':'Synthetic omitted important finding','important':True,'evidence':{'document_id':d['document_id'],'start_char':0,'end_char':10,'quote':text[:10]}}]
        record=self.inventory.import_labels(self.frame['inventory_id'],labels)
        result=self.inventory.rank(self.frame['inventory_id'],'B0',record['label_id'],999)['metrics']
        self.assertEqual(result['important_total_including_omissions'],2);self.assertEqual(result['high_impact_recall'],.5)
        self.assertEqual(result['misses'],['omission:0']);self.assertEqual(result['label_status'],'developer_evaluated_only')
        labels['labels']=[]
        with self.assertRaises(CreditError):self.inventory.import_labels(self.frame['inventory_id'],labels)

    def test_fake_independence_and_bad_evidence_rejected(self):
        self.build();labels=self.labels();labels.update(label_kind='external_attested',blind_to_outputs=True,independence_receipt='a'*64)
        with self.assertRaises(CreditError):self.inventory.import_labels(self.frame['inventory_id'],labels)
        labels=self.labels();labels['omissions']=[{'description':'fake','important':True,'evidence':{'document_id':'x','start_char':0,'end_char':2,'quote':'XX'}}]
        with self.assertRaises(CreditError):self.inventory.import_labels(self.frame['inventory_id'],labels)

    def test_restart_retry_cutoff_and_cli(self):
        frame=self.build();self.assertEqual(self.inventory.get(frame['inventory_id']),frame)
        retry=self.inventory.create(frame['before_document']['document_id'],frame['after_document']['document_id'],CUTOFF,'source_available')
        self.assertEqual(retry,frame)
        with self.assertRaises(CreditError):self.inventory.create(None,frame['after_document']['document_id'],'2025-07-31T00:00:00Z','source_available')
        r=subprocess.run([sys.executable,'-m','credit_monitor','--store',str(self.root/'store'),'inventory-rank','--id',frame['inventory_id']],text=True,capture_output=True)
        self.assertEqual(r.returncode,0,r.stdout);self.assertEqual(len(json.loads(r.stdout)['items']),len(frame['items']))
        self.assertEqual(self.terms.get(self.version['version_id'])['approval_state'],'stale_source_binding')


if __name__=='__main__':__import__('unittest').main()
