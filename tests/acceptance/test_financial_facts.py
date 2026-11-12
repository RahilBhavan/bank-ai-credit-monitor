"""C04/C06 accounting checks. Synthetic perturbations are not independent financial labels."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from credit_monitor.evidence import CreditError
from credit_monitor.financial import CIK, START, END, normalized_amount, validate_batch
from credit_monitor.financial_store import FinancialService
from credit_monitor.store import Store


def fixture():
    base = {'issuer_id':CIK,'unit':'USD','start':START,'end':END,'context':'consolidated_entity',
            'filed_date':'2025-10-31','accession':'0000320193-25-000079',
            'source_url':'synthetic://cashflow','source_sha256':'a'*64,'source_pointer':'/synthetic/statement',
            'validity':'ok'}
    return {'schema_version':'0.1','source_kind':'synthetic','facts':[
        {**base,'metric':'operating_cash_flow','value':'111482000000','sign_rule':'signed_cash_flow'},
        {**base,'metric':'capital_expenditures','value':'12715000000','sign_rule':'positive_payment'}]}


class FinancialFacts(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.directory = Path(self.tmp.name)
        self.service = FinancialService(Store(self.directory))
        self.batch = fixture()

    def put(self, batch=None):
        return self.service.import_synthetic(batch or self.batch)

    def calc(self, cutoff='2025-11-02T00:00:00Z',mode='source_available',kind='synthetic'):
        return self.service.calculate(CIK,START,END,cutoff,mode,kind)

    def test_fcf_exact_with_lineage(self):
        self.put(); r=self.calc()
        self.assertEqual((r['status'],r['value'],r['unit']),('computed','98767000000','USD'))
        self.assertTrue(r['definition_id']); self.assertEqual(len(r['inputs']),2)
        self.assertIn('fact_id',r['inputs']['operating_cash_flow']['fact'])
        self.assertEqual(r['human_validation'],'pending'); self.assertNotIn('headroom',r)

    def test_signed_statement_outflow_normalizes_once(self):
        f=self.batch['facts'][1]; f.update(value='-12715000000',sign_rule='statement_negative_outflow')
        self.put(); self.assertEqual(self.calc()['value'],'98767000000')

    def test_sign_mismatches_abstain(self):
        for value,rule in [('-12715000000','positive_payment'),('12715000000','statement_negative_outflow'),('12715000000','signed_cash_flow')]:
            with self.subTest(rule=rule):
                b=fixture(); b['facts'][1].update(value=value,sign_rule=rule)
                # pure selection avoids cross-case persisted conflicts
                from credit_monitor.financial import calculate
                rows=[{**f,'fact_id':str(i),'source_kind':'synthetic','ingested_at':'2025-11-01T00:00:00Z'} for i,f in enumerate(b['facts'])]
                r=calculate(rows,CIK,START,END,'2025-11-02T00:00:00Z','source_available','synthetic')
                self.assertEqual(r['status'],'uncomputed'); self.assertIsNone(r['value'])

    def test_context_unit_period_and_entity_mismatches(self):
        for field,value in [('unit','EUR'),('start','2025-01-01'),('context','segment'),('issuer_id','0000923796')]:
            with self.subTest(field=field):
                from credit_monitor.financial import calculate
                b=fixture(); b['facts'][1][field]=value
                rows=[{**f,'fact_id':str(i),'source_kind':'synthetic','ingested_at':'2025-11-01T00:00:00Z'} for i,f in enumerate(b['facts'])]
                self.assertEqual(calculate(rows,CIK,START,END,'2025-11-02T00:00:00Z','source_available','synthetic')['status'],'uncomputed')

    def test_before_filing_and_intraday_cutoff(self):
        self.put()
        for cut in ['2025-10-30T23:59:59Z','2025-10-31T22:00:00Z']:
            self.assertEqual(self.calc(cut)['status'],'uncomputed')
        self.assertEqual(self.calc('2025-11-01T04:00:00Z')['status'],'computed')

    def test_system_known_import_time_not_upstream_time(self):
        with patch('credit_monitor.financial_store.now',return_value='2026-11-09T17:00:00Z'):
            self.put()
        self.assertEqual(self.calc(mode='system_known')['status'],'uncomputed')
        self.assertEqual(self.calc('2026-11-09T17:00:00Z','system_known')['status'],'computed')

    def revision(self):
        b=fixture()
        for f in b['facts']:
            f.update(filed_date='2026-02-02',accession='0000320193-26-000006')
        b['facts'][0]['value']='100000000000'
        return b

    def test_revision_history_and_immutable_past_decision(self):
        self.put(); old=self.calc(); self.put(self.revision())
        self.assertEqual(self.calc()['value'],'98767000000')
        new=self.calc('2026-02-04T00:00:00Z')
        self.assertEqual(new['value'],'87285000000')
        self.assertEqual(len(new['inputs']['operating_cash_flow']['history']),2)
        self.assertEqual(self.service.calculation(old['calculation_id']),old)
        self.assertEqual(len(self.service.history()['facts']),4)

    def test_newer_invalid_blocks_stale_fallback(self):
        self.put(); b=self.revision(); b['facts'][0]['validity']='invalid_metadata'; self.put(b)
        self.assertEqual(self.calc('2026-02-04T00:00:00Z')['status'],'uncomputed')

    def test_same_date_conflict_blocks(self):
        self.put(); b=fixture(); b['facts'][0]['value']='100'; self.put(b)
        self.assertEqual(self.calc()['status'],'uncomputed')

    def test_mixed_filing_versions_block(self):
        self.put(); b=self.revision(); b['facts']=b['facts'][:1]; self.put(b)
        self.assertEqual(self.calc('2026-02-04T00:00:00Z')['reasons'],['mixed_filing_versions'])

    def test_missing_is_not_zero(self):
        self.batch['facts']=self.batch['facts'][:1]; self.put()
        self.assertIsNone(self.calc()['value'])

    def test_duplicate_restart_and_immutable_ids(self):
        first=self.put(); old=self.calc()
        self.service=FinancialService(Store(self.directory))
        retry=self.put(); self.assertEqual(retry['batch_id'],first['batch_id'])
        self.assertEqual(retry['status'],'already_imported'); self.assertEqual(self.calc(),old)

    def test_real_and_synthetic_do_not_mix(self):
        self.put(); self.assertEqual(self.calc(kind='real_source')['status'],'uncomputed')
        self.batch['source_kind']='real_source'
        with self.assertRaises(CreditError): self.put()

    def test_unsupported_geo_and_period(self):
        for issuer,start in [('0000923796',START),(CIK,'2025-01-01')]:
            with self.assertRaisesRegex(CreditError,'only Apple'):
                self.service.calculate(issuer,start,END,'2026-01-01T00:00:00Z','source_available','synthetic')

    def test_tampered_blob_detected(self):
        p=self.put(); (self.directory/'blobs'/p['batch_id']).write_text('{}')
        with self.assertRaisesRegex(CreditError,'hash mismatch'): self.calc()

    def test_closed_bounded_import(self):
        for value in ['NaN','Infinity','1e10',True,'9'*31]:
            b=fixture(); b['facts'][0]['value']=value
            with self.assertRaises(CreditError): validate_batch(b)
        self.batch['facts'][0]['approval']='approved'
        with self.assertRaises(CreditError): self.put()

    def test_exact_decimal_no_context_rounding(self):
        self.batch['facts'][0]['value']='123456789012345678901234567890.123456789012'
        self.batch['facts'][1]['value']='0.000000000001'; self.put()
        self.assertEqual(self.calc()['value'],'123456789012345678901234567890.123456789011')

    def test_real_snapshot_coverage_blocks_future_latest_selection(self):
        from credit_monitor.financial import calculate
        rows=[{**f,'fact_id':str(i),'source_kind':'real_source','ingested_at':'2026-11-09T00:00:00Z',
               'upstream_captured_at':'2026-09-21T22:17:57Z'} for i,f in enumerate(fixture()['facts'])]
        r=calculate(rows,CIK,START,END,'2026-11-10T00:00:00Z','system_known','real_source')
        self.assertEqual(r['status'],'uncomputed')
        self.assertEqual(r['reasons'],['as_of_after_snapshot_coverage'])

    def test_accounting_does_not_approve_contract(self):
        self.put(); self.calc()
        from contextlib import closing
        with closing(Store(self.directory).connect()) as db:
            self.assertIsNone(db.execute("SELECT name FROM sqlite_master WHERE name='term_decisions'").fetchone())


if __name__=='__main__': unittest.main()
