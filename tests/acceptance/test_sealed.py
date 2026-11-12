"""Synthetic protocol state examples; no independent custodian/cohort acquired."""
from tempfile import TemporaryDirectory
from pathlib import Path
import unittest
from copy import deepcopy
from credit_monitor.evidence import CreditError,fingerprint
from credit_monitor.sealed import CohortProtocol
class Sealed(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.s=CohortProtocol(Path(self.tmp.name)/'cohorts.sqlite')
        self.rules={'schema_version':'sealed-ratio-cohort.v1','include':'Issuer-published as-defined ratio with observable component bridge','exclude':['0001825155','0000923796','0000320193'],'minimum_issuers':12,'minimum_families':3,'minimum_periods':2,'retain_incomplete_negatives':True,'builder_ids':['builder'],'custodian':None,'custodian_receipt':None}
    def cases(self):return [{'id':str(i)+'-'+str(p),'issuer':'unseen-'+str(i),'family':'f'+str(i%3),'period':str(p),'split':'sealed','exposed':False,'source_hash':'a'*64,'oracle_hash':'b'*64,'target':'published_reconstruction','complete':i!=0,'label_origin':'external_dataset_or_custodian'} for i in range(12) for p in range(2)]
    def test_no_custodian_cannot_establish_sealed_success(self):
        key=self.s.plan(self.rules)['id'];cases=self.cases();self.s.commit(key,fingerprint(cases),'c'*64,'d'*64,'synthetic commitment')
        r=self.s.reveal(key,cases,'synthetic reveal');self.assertEqual(r['evidence_tier'],'developer_evaluated_only');self.assertEqual(r['coverage']['missing'],[])
        r=self.s.record_run(key,'e'*64,'synthetic run receipt');self.assertEqual(r['status'],'recorded_once');self.assertEqual(r['human_validation'],'pending')
        with self.assertRaises(CreditError):self.s.record_run(key,'f'*64,'retry')
    def test_exposure_excluded_and_commitment_denied(self):
        key=self.s.plan(self.rules)['id'];cases=self.cases();self.s.commit(key,fingerprint(cases),'c'*64,'d'*64,'receipt')
        bad=deepcopy(cases);bad[0]['issuer']='0001825155'
        with self.assertRaises(CreditError):self.s.reveal(key,bad,'receipt')
        bad=deepcopy(cases);bad[0]['exposed']=True
        # Recommit is refused; locked before reveal, old commitment cannot silently change.
        with self.assertRaises(CreditError):self.s.commit(key,fingerprint(bad),'c'*64,'d'*64,'retune')
        self.assertEqual(self.s.get(key)['stage'],'committed')
    def test_incomplete_coverage_visible_and_builder_custodian_denied(self):
        key=self.s.plan(self.rules)['id'];cases=self.cases()[:2];self.s.commit(key,fingerprint(cases),'c'*64,'d'*64,'receipt');r=self.s.reveal(key,cases,'receipt');self.assertTrue(r['coverage']['missing'])
        bad=deepcopy(self.rules);bad['custodian']='builder';bad['custodian_receipt']='self claim'
        with self.assertRaises(CreditError):self.s.plan(bad)
    def test_committed_exposed_or_excluded_cases_still_denied(self):
        for field,value in [('issuer','0001825155'),('exposed',True)]:
            rules=deepcopy(self.rules);rules['include']+=' '+field;key=self.s.plan(rules)['id'];cases=self.cases();cases[0][field]=value
            self.s.commit(key,fingerprint(cases),'c'*64,'d'*64,'SYNTHETIC')
            with self.assertRaises(CreditError):self.s.reveal(key,cases,'SYNTHETIC')
            self.assertEqual(self.s.get(key)['stage'],'committed')
