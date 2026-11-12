"""S2 graph/review persistence and synthetic C02/C03/C05/C09 behavior."""
from contextlib import closing
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from credit_monitor.evidence import CreditError
from credit_monitor.store import Store
from credit_monitor.terms import validate_proposal
from credit_monitor.term_store import TermService
from credit_monitor.term_extraction import extract_candidates

ROOT=Path(__file__).resolve().parents[2]
SCRATCH=Path.home()/'scratch/bank-ai-credit-monitor/s2-acceptance'
CIK='0000000001'
ASOF='2026-11-09T23:59:59+00:00'
DAY='2025-06-30'
HTML='''<html><body><h1>SYNTHETIC AGREEMENT — no real borrower or GEO assessment</h1>
<p>Borrower: Synthetic Example LLC. Scope: Borrower consolidated.</p>
<p>Defined debt is USD 600000000 as of June 30, 2025.</p>
<p>Contractual EBITDA is USD 200000000 for July 1, 2024 through June 30, 2025.</p>
<p>Eligible addbacks are USD 80000000 with a USD 50000000 cap for July 1, 2024 through June 30, 2025.</p>
<p>Total leverage is defined debt divided by contractual EBITDA.</p>
<h2>Section 6.09 Certain Financial Covenants</h2>
<p>(a) Total Leverage Ratio. Borrower will not permit its Total Leverage Ratio on the last day of each of its fiscal quarters to exceed the following ratio.</p>
<table><tr><th>Period</th><th>Ratio</th></tr>
<tr><td>January 1, 2025 through September 30, 2025</td><td>3.50:1.00</td></tr>
<tr><td>October 1, 2025 and thereafter</td><td>3.00:1.00</td></tr></table>
<p>(b) First Lien Leverage Ratio. A separate test is outside this fixture.</p>
<p>No exceptions alter this synthetic test.</p></body></html>'''


class TermFixture(unittest.TestCase):
    def setUp(self):
        SCRATCH.mkdir(parents=True,exist_ok=True)
        self.temp=tempfile.TemporaryDirectory(dir=SCRATCH)
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        (self.root/'source.htm').write_text(HTML)
        self.manifest={'schema_version':'0.1','issuer':{'cik':CIK,'legal_name':'SYNTHETIC EXAMPLE — not a real company'},
            'family_id':'synthetic-credit','currency':'USD','documents':[{
            'accession':'0000000001-25-000001','filename':'source.htm',
            'source_url':'https://www.sec.gov/Archives/edgar/data/1/000000000125000001/source.htm',
            'path':'source.htm','sha256':sha256(HTML.encode()).hexdigest(),'representation':'synthetic_html',
            'role':'predecessor','filed_date':'2025-07-17','captured_at':'2026-11-09T16:00:00+00:00',
            'source_kind':'synthetic','coverage':'complete_document','predecessors':[],
            'report_period':None,'event_date':'2025-07-14','availability_basis':'filing_date_conservative'}]}
        self.manifest_path=self.root/'manifest.json'
        self.manifest_path.write_text(json.dumps(self.manifest))
        self.store=Store(self.root/'store')
        self.store.import_manifest(self.manifest_path)
        self.doc=self.store.documents(CIK)[0]
        self.text=self.store.text(self.doc)
        self.service=TermService(self.store)
        self.proposal=self.make_proposal()

    def evidence(self,quote):
        start=self.text.index(quote)
        return {'document_id':self.doc['document_id'],'text_sha256':self.doc['text_sha256'],
                'start_char':start,'end_char':start+len(quote),'quote':quote}

    def make_proposal(self):
        def item(identifier,name,quote,kind='input',value=None,period=None,formula=None,refs=None):
            return {'term_id':identifier,'name':name,'kind':kind,'unit':'ratio' if identifier=='leverage' else 'USD',
                    'value':value,'period':period,'formula':formula,'definition_refs':refs or [],
                    'evidence':[self.evidence(quote)],'unresolved':[],'cap':None,'eligibility_period':None}
        return {'schema_version':'0.1','issuer_id':CIK,'family_id':'synthetic-credit','facility_id':'synthetic-revolver',
                'borrower_names':['Synthetic Example LLC'],'consolidation_scope':'Borrower consolidated',
                'source_kind':'synthetic','source_document_ids':[self.doc['document_id']],
                'root_term':'leverage','effective_from':'2025-01-01','effective_to':None,'testing_dates':[DAY],
                'measurement_period':{'start':'2024-07-01','end':DAY},
                'terms':[item('debt','Defined funded debt','Defined debt is USD 600000000 as of June 30, 2025.',value='600000000',period={'kind':'instant','start':None,'end':DAY}),
                         item('ebitda','Contractual EBITDA','Contractual EBITDA is USD 200000000 for July 1, 2024 through June 30, 2025.',value='200000000',period={'kind':'four_quarters','start':'2024-07-01','end':DAY}),
                         item('leverage','Total leverage','Total leverage is defined debt divided by contractual EBITDA.',kind='definition',formula={'op':'divide','args':[{'ref':'debt'},{'ref':'ebitda'}]},refs=['debt','ebitda'])],
                'thresholds':[{'start':'2025-01-01','end':None,'comparator':'<=','value':'3.50',
                               'evidence':[self.evidence('January 1, 2025 through September 30, 2025 | 3.50:1.00')]}],
                'exceptions':[],'unresolved':[]}

    def propose(self,proposal=None,revision=0,key='proposal-1'):
        return self.service.propose(proposal or self.proposal,revision,key)

    def approve(self,version):
        return self.service.decide(version['version_id'],version['proposal_hash'],version['revision'],'approve',
                                   'synthetic_test','Synthetic fixture engineering test; no domain validation','approve-1',True)

    def calculate(self,version):
        return self.service.calculate(version['version_id'],DAY,ASOF,'source_available')

    def with_addback(self):
        value=deepcopy(self.proposal)
        value['terms'].insert(2,{'term_id':'adjustment','name':'Synthetic eligible capped addback','kind':'addback','unit':'USD',
            'value':'80000000','period':{'kind':'four_quarters','start':'2024-07-01','end':DAY},'formula':None,
            'definition_refs':[],'evidence':[self.evidence('Eligible addbacks are USD 80000000 with a USD 50000000 cap for July 1, 2024 through June 30, 2025.')],
            'unresolved':[],'cap':'50000000','eligibility_period':{'start':'2024-07-01','end':DAY}})
        root=value['terms'][-1]
        root['formula']={'op':'divide','args':[{'ref':'debt'},{'op':'sum','args':[{'ref':'ebitda'},{'ref':'adjustment'}]}]}
        root['definition_refs']=['debt','ebitda','adjustment']
        return value


class TermsAcceptance(TermFixture):
    def test_c02_cited_table_candidates_and_missing_section_need_review(self):
        result=extract_candidates(self.store,self.doc['document_id'])
        self.assertEqual(result['status'],'needs_review')
        self.assertEqual(len(result['candidates']),2)
        self.assertEqual(result['candidates'][0]['value'],'3.50')
        self.assertEqual(result['candidates'][1]['start'],'2025-10-01')
        for candidate in result['candidates']:
            span=candidate['evidence']
            self.assertEqual(self.text[span['start_char']:span['end_char']],span['quote'])
            self.assertEqual(candidate['approval_state'],'proposed')
            context=candidate['context_evidence']
            self.assertEqual(self.text[context['start_char']:context['end_char']],context['quote'])
            self.assertIn('Certain Financial Covenants',context['quote'])
            self.assertIn('fiscal quarters',context['quote'])
        self.assertIn('approved_definition_closure',result['unresolved'])

    def test_c05_exact_synthetic_ratio_scope_and_headroom(self):
        proposed=self.propose()
        self.assertEqual(self.calculate(proposed)['status'],'uncomputed')
        approved=self.approve(proposed)
        result=self.calculate(approved)
        self.assertEqual(result['status'],'computed')
        self.assertEqual(result['value']['numerator'],'3')
        self.assertEqual(result['value']['denominator'],'1')
        self.assertEqual(result['value']['display_2dp'],'3.00')
        self.assertEqual(result['comparison']['headroom_ratio']['display_2dp'],'0.50')
        self.assertTrue(result['comparison']['arithmetic_satisfied'])
        self.assertEqual(result['source_kind'],'synthetic')
        self.assertEqual(result['human_validation'],'pending')
        self.assertNotIn('compliant',result)

    def test_formula_change_invalidates_old_approval_and_calculation(self):
        approved=self.approve(self.propose())
        result=self.calculate(approved)
        changed=deepcopy(self.proposal)
        changed['thresholds'][0]['value']='2.50'
        new=self.propose(changed,approved['revision'],'proposal-2')
        self.assertEqual(new['sequence'],2)
        self.assertEqual(self.service.get(approved['version_id'])['approval_state'],'superseded')
        self.assertIn('stale_approval',self.calculate(approved)['missing'])
        self.assertEqual(self.calculate(new)['status'],'uncomputed')
        self.assertEqual(self.service.calculation(result['calculation_id'])['current_validity'],'stale_or_unapproved')
        with self.assertRaises(CreditError) as err:
            self.service.decide(approved['version_id'],approved['proposal_hash'],new['revision'],'approve','synthetic_test','obsolete','obsolete',True)
        self.assertEqual(err.exception.code,'stale_approval')
        self.assertEqual(len(self.service.history(new['version_id'])['versions']),2)

    def test_missing_definition_cycle_and_unknown_operator_never_compute(self):
        for mutation in ['missing','cycle','operator']:
            p=deepcopy(self.proposal)
            p['facility_id']='facility-'+mutation
            if mutation=='missing':
                p['terms']=p['terms'][1:]
            elif mutation=='cycle':
                p['terms'][-1]['formula']={'op':'divide','args':[{'ref':'leverage'},{'ref':'ebitda'}]}
                p['terms'][-1]['definition_refs']=['leverage','ebitda']
            else:
                p['terms'][-1]['formula']['op']='execute_python'
            v=self.propose(p,0,'p-'+mutation)
            self.assertEqual(v['approval_state'],'needs_review')
            self.assertEqual(self.calculate(v)['status'],'uncomputed')
            with self.assertRaises(CreditError):self.approve(v)

    def test_cap_enforced_and_missing_cap_cannot_approve(self):
        p=self.with_addback()
        v=self.approve(self.propose(p))
        result=self.calculate(v)
        self.assertEqual(result['value']['display_2dp'],'2.40')
        adjustment=next(t for t in result['formula_trace'] if t['term_id']=='adjustment')
        self.assertEqual(adjustment['value']['numerator'],'50000000')
        p['terms'][2]['cap']=None
        v2=self.propose(p,v['revision'],'p2')
        self.assertIn('missing_addback_cap:adjustment',v2['issues'])
        self.assertEqual(self.calculate(v2)['status'],'uncomputed')
        with self.assertRaises(CreditError):self.approve(v2)

    def test_repeated_addback_reference_is_blocked(self):
        p=self.with_addback()
        p['terms'][-1]['formula']['args'][1]['args'].append({'ref':'adjustment'})
        v=self.propose(p)
        self.assertIn('repeated_addback_dependency:adjustment',v['issues'])
        with self.assertRaises(CreditError):self.approve(v)

    def test_zero_denominator_period_mismatch_and_units(self):
        for change in ['zero','period','unit','eligibility']:
            p=self.with_addback() if change=='eligibility' else deepcopy(self.proposal)
            p['facility_id']='facility-'+change
            if change=='zero':p['terms'][1]['value']='0'
            elif change=='period':p['terms'][1]['period']['start']='2025-01-01'
            elif change=='unit':p['terms'][1]['unit']='ratio'
            else:p['terms'][2]['eligibility_period']['start']='2025-01-01'
            v=self.approve(self.propose(p,0,'p-'+change))
            result=self.calculate(v)
            self.assertEqual(result['status'],'uncomputed')
            self.assertIsNone(result['value'])
            self.assertNotIn('comparison',result)

    def test_unresolved_exception_effective_date_and_schedule_gap(self):
        for change in ['exception','effective','gap','overlap']:
            p=deepcopy(self.proposal);p['facility_id']='facility-'+change
            if change=='exception':p['exceptions']=[{'exception_id':'x','disposition':'unresolved','evidence':[]}]
            elif change=='effective':p['effective_from']=None
            elif change=='gap':p['thresholds'][0]['start']='2025-07-01'
            else:p['thresholds'].append(deepcopy(p['thresholds'][0]))
            v=self.propose(p,0,'p-'+change)
            with self.assertRaises(CreditError):self.approve(v)
            self.assertEqual(self.calculate(v)['status'],'uncomputed')

    def test_reversed_comparator_retains_literal_semantics(self):
        p=deepcopy(self.proposal);p['thresholds'][0]['comparator']='>='
        v=self.approve(self.propose(p));r=self.calculate(v)
        self.assertFalse(r['comparison']['arithmetic_satisfied'])
        self.assertEqual(r['comparison']['headroom_ratio']['display_2dp'],'-0.50')

    def test_exact_quoted_span_and_schema_must_validate(self):
        for change in ['quote','offset','unknown','ref','root']:
            p=deepcopy(self.proposal)
            if change=='quote':p['terms'][0]['evidence'][0]['quote']='fabricated'
            elif change=='offset':p['terms'][0]['evidence'][0]['start_char']+=1
            elif change=='unknown':p['actor_id']='fake-reviewer'
            elif change=='ref':p['terms'][-1]['definition_refs']=[]
            else:p['root_term']='debt'
            with self.assertRaises(CreditError):self.propose(p)

    def test_proposal_and_decision_idempotency_and_payload_binding(self):
        v=self.propose();again=self.propose()
        self.assertEqual(v['version_id'],again['version_id'])
        p=deepcopy(self.proposal);p['terms'][0]['value']='601000000'
        with self.assertRaises(CreditError) as err:self.propose(p)
        self.assertEqual(err.exception.code,'idempotency_conflict')
        approved=self.approve(v)
        self.assertEqual(self.approve(v)['revision'],approved['revision'])
        with self.assertRaises(CreditError):
            self.service.decide(v['version_id'],'0'*64,v['revision'],'approve','synthetic_test','changed','approve-1',True)

    def test_c09_concurrent_revision_edits_only_one_commits(self):
        def submit(key):
            try:return self.propose(key=key)['version_id']
            except CreditError as e:return e.code
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(submit,['concurrent-a','concurrent-b']))
        self.assertEqual(results.count('revision_conflict'),1)
        with closing(sqlite3.connect(self.root/'store/credit.sqlite3')) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM term_versions').fetchone()[0],1)

    def test_proposal_only_cannot_self_approve_and_no_attestation_no_approval(self):
        v=self.propose()
        with self.assertRaises(CreditError):
            TermService(self.store,'proposal_only').decide(v['version_id'],v['proposal_hash'],v['revision'],'approve','synthetic_test','model said yes','model',True)
        with self.assertRaises(CreditError):
            self.service.decide(v['version_id'],v['proposal_hash'],v['revision'],'approve','synthetic_test','not attested','no-attestation',False)
        self.assertEqual(self.service.get(v['version_id'])['approval_state'],'proposed')

    def test_restart_keeps_approval_history_and_rejection_revokes_result(self):
        approved=self.approve(self.propose());r=self.calculate(approved)
        restarted=TermService(Store(self.root/'store'))
        self.assertEqual(restarted.get(approved['version_id'])['approval_state'],'approved')
        rejected=restarted.decide(approved['version_id'],approved['proposal_hash'],approved['revision'],'reject','synthetic_test','withdraw synthetic decision','withdraw')
        self.assertEqual(rejected['approval_state'],'rejected')
        self.assertEqual(restarted.calculate(approved['version_id'],DAY,ASOF,'source_available')['status'],'uncomputed')
        self.assertEqual(restarted.calculation(r['calculation_id'])['current_validity'],'stale_or_unapproved')
        self.assertEqual(len(restarted.history(approved['version_id'])['decisions']),2)

    def test_new_source_bytes_invalidate_exact_source_binding(self):
        approved=self.approve(self.propose());r=self.calculate(approved)
        raw=(HTML+'<p>New amendment interpretation requires review.</p>').encode()
        (self.root/'source.htm').write_bytes(raw)
        self.manifest['documents'][0]['sha256']=sha256(raw).hexdigest()
        self.manifest_path.write_text(json.dumps(self.manifest))
        self.store.import_manifest(self.manifest_path)
        self.assertEqual(self.service.get(approved['version_id'])['approval_state'],'stale_source_binding')
        self.assertIn('stale_approval',self.calculate(approved)['missing'])
        self.assertEqual(self.service.calculation(r['calculation_id'])['current_validity'],'stale_or_unapproved')

    def test_temporal_cutoff_excludes_sources_and_later_decisions(self):
        approved=self.approve(self.propose())
        r=self.service.calculate(approved['version_id'],DAY,'2025-07-16T23:59:59-04:00','source_available')
        self.assertEqual(r['status'],'uncomputed')
        actual=self.service.calculate(approved['version_id'],DAY,'2025-07-17T23:59:59-04:00','system_known')
        self.assertIn('approval_or_proposal_after_cutoff',actual['missing'])
        reconstructed=self.service.calculate(approved['version_id'],DAY,'2025-07-17T23:59:59-04:00','source_available')
        self.assertEqual(reconstructed['status'],'computed')

    def test_input_currency_finite_numbers_and_expression_budget(self):
        for change in ['currency','nan','depth']:
            p=deepcopy(self.proposal)
            if change=='currency':p['terms'][0]['unit']='CAD'
            elif change=='nan':p['terms'][0]['value']='NaN'
            else:
                node={'ref':'debt'}
                for _ in range(14):node={'op':'sum','args':[node,{'const':'0','unit':'USD'}]}
                p['terms'][-1]['formula']=node;p['terms'][-1]['definition_refs']=['debt']
            with self.assertRaises(CreditError):validate_proposal(p)

    def test_real_source_like_partial_fixture_cannot_get_synthetic_or_human_approval(self):
        # Adversarial operator metadata claiming real origin; not a real-source observation.
        manifest=deepcopy(self.manifest)
        manifest['documents'][0].update(source_kind='real_source',representation='html',coverage='excerpt')
        self.manifest_path.write_text(json.dumps(manifest))
        store=Store(self.root/'claimed-real-store');store.import_manifest(self.manifest_path)
        doc=store.documents(CIK)[0]
        p=deepcopy(self.proposal);p['source_kind']='real_source';p['source_document_ids']=[doc['document_id']]
        for field in [t['evidence'] for t in p['terms']]+[t['evidence'] for t in p['thresholds']]:
            for span in field:span['document_id']=doc['document_id']
        service=TermService(store);v=service.propose(p,0,'real-like')
        self.assertEqual(v['approval_state'],'needs_review')
        for scope in ['synthetic_test','human_review']:
            with self.assertRaises(CreditError):
                service.decide(v['version_id'],v['proposal_hash'],v['revision'],'approve',scope,'Negative boundary test only',scope,True)
        result=service.calculate(v['version_id'],DAY,ASOF,'source_available')
        self.assertEqual(result['status'],'uncomputed')
        self.assertEqual(result['human_validation'],'pending')

    def test_concurrent_approval_and_rejection_only_one_revision_commits(self):
        v=self.propose()
        def decide(which):
            try:
                return self.service.decide(v['version_id'],v['proposal_hash'],v['revision'],which,'synthetic_test','Concurrency test',which,True)['revision']
            except CreditError as err:return err.code
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(decide,['approve','reject']))
        self.assertEqual(results.count('revision_conflict'),1)
        self.assertEqual(len(self.service.history(v['version_id'])['decisions']),1)

    def test_missing_covenant_section_and_corrupt_source_fail_closed(self):
        raw=b'<p>No operative covenant section in this fixture.</p>'
        (self.root/'source.htm').write_bytes(raw)
        self.manifest['documents'][0]['sha256']=sha256(raw).hexdigest()
        self.manifest_path.write_text(json.dumps(self.manifest))
        imported=self.store.import_manifest(self.manifest_path)
        doc_id=imported['document_ids'][0]
        extracted=extract_candidates(self.store,doc_id)
        self.assertEqual(extracted['candidates'],[])
        self.assertEqual(extracted['status'],'needs_review')
        self.assertIn('complete_total_leverage_section_not_located',extracted['unresolved'])
        (self.store.blobs/self.doc['text_sha256']).write_text('tamper')
        with self.assertRaises(CreditError):self.propose()

    def test_only_approved_testing_and_effective_dates_apply(self):
        p=deepcopy(self.proposal);p['effective_from']='2025-07-01'
        v=self.approve(self.propose(p))
        r=self.calculate(v)
        self.assertIn('outside_effective_interval',r['missing'])
        other=self.service.calculate(v['version_id'],'2025-09-30',ASOF,'source_available')
        self.assertIn('not_an_approved_testing_date',other['missing'])

    def test_cli_propose_approve_calculate_uses_separate_processes(self):
        proposal_path=self.root/'proposal.json';proposal_path.write_text(json.dumps(self.proposal))
        def cli(*args):
            result=subprocess.run([sys.executable,'-B','-m','credit_monitor','--store',str(self.root/'store'),*args],cwd=ROOT,capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            return json.loads(result.stdout)
        v=cli('propose-terms','--proposal',str(proposal_path),'--expected-revision','0','--key','cli-p')
        a=cli('decide-terms','--version',v['version_id'],'--proposal-hash',v['proposal_hash'],'--expected-revision',str(v['revision']),'--decision','approve','--scope','synthetic_test','--reason','Synthetic test only','--key','cli-a','--attest-reviewed')
        r=cli('calculate-contract','--version',v['version_id'],'--testing-date',DAY,'--as-of',ASOF,'--mode','source_available')
        self.assertEqual(r['value']['display_2dp'],'3.00')
        self.assertEqual(a['decision']['qualification_status'],'synthetic_test_only')
        self.assertEqual(cli('term-history','--version',v['version_id'])['versions'][0]['approval_state'],'approved')


if __name__=='__main__':unittest.main()
