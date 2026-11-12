"""Exposed C12 oracles authored before published reconstruction behavior."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest
from credit_monitor.store import Store
from credit_monitor.evidence import CreditError
from credit_monitor.published import PublishedService, reconstruct

FIXTURE=Path(__file__).resolve().parents[2]/'fixtures/source-backed/telus-2024q1'


class PublishedRatios(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.service=PublishedService(Store(Path(self.tmp.name)))
        self.payload=self.service.load_fixture(FIXTURE/'manifest.json')

    def calc(self,payload=None,cutoff='2024-06-01T00:00:00Z',mode='source_available'):
        return reconstruct(payload or self.payload,cutoff,mode)

    def test_both_published_ratios_and_exact_fractions(self):
        r=self.calc();self.assertEqual(r['status'],'reproduced')
        self.assertEqual([(x['numerator'],x['denominator'],x['display']) for x in r['periods']],[(90,31,'2.9'),(17,6,'2.8')])
        self.assertEqual(r['evidence_tier'],'published_reconstruction');self.assertEqual(r['operative_contract_review'],'pending')
        self.assertNotIn('compliant',r);self.assertNotIn('headroom',r)

    def test_missing_adjustment_cap_and_period_unresolved(self):
        for field in ['adjustment','cap','period','denominator_context']:
            b=deepcopy(self.payload)
            if field=='adjustment':del b['oracle']['periods'][0]['fields']['agreement_adjustment']
            elif field=='cap':b['oracle']['cap_note_span']=None
            elif field=='period':b['oracle']['periods'][0]['period_span']=None
            else:b['oracle']['denominator_span']=None
            with self.subTest(field=field):self.assertEqual(self.calc(b)['status'],'unresolved')

    def test_naive_denominator_ast_cannot_reproduce(self):
        b=deepcopy(self.payload);b['oracle']['formula']['args'][1]={'ref':'base_ebitda'}
        self.assertEqual(self.calc(b)['status'],'unresolved')

    def test_wrong_value_span_and_unit_refused(self):
        for what in ['value','span','unit','period']:
            b=deepcopy(self.payload)
            f=b['oracle']['periods'][0]['fields']['credit']
            if what=='value':f['value']='1'
            elif what=='span':f['span']['start']+=1
            elif what=='period':f['period']='2023-12-31'
            else:b['oracle']['unit']='EUR_millions'
            with self.subTest(what=what):self.assertEqual(self.calc(b)['status'],'unresolved')

    def test_before_filing_and_before_ingestion_unavailable(self):
        self.assertEqual(self.calc(cutoff='2024-03-31T23:59:59Z')['status'],'unresolved')
        self.assertEqual(self.calc(mode='system_known')['status'],'unresolved')
        self.assertEqual(self.calc(cutoff='2027-01-01T00:00:00Z',mode='system_known')['status'],'reproduced')

    def test_retry_restart_and_saved_history(self):
        first=self.service.run(FIXTURE/'manifest.json','2024-06-01T00:00:00Z','source_available')
        second=PublishedService(Store(Path(self.tmp.name))).run(FIXTURE/'manifest.json','2024-06-01T00:00:00Z','source_available')
        self.assertEqual(first,second);self.assertEqual(self.service.get(first['calculation_id']),first)

    def test_import_tamper_detected(self):
        import shutil
        d=Path(self.tmp.name)/'bad';shutil.copytree(FIXTURE,d)
        (d/'source-transcription.txt').write_text('different')
        with self.assertRaises(CreditError):self.service.load_fixture(d/'manifest.json')

    def test_reported_ratio_mismatch_visible(self):
        b=deepcopy(self.payload);f=b['oracle']['periods'][0]['fields']['issuer_ratio'];f['value']='2.8'
        self.assertEqual(self.calc(b)['status'],'unresolved')

    def test_unknown_fields_cannot_grant_authority(self):
        b=deepcopy(self.payload);b['oracle']['approved']=True
        self.assertEqual(self.calc(b)['status'],'unresolved')


if __name__=='__main__':unittest.main()
