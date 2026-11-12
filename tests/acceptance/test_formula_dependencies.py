"""C13/C14 mechanical impact cases; no real amendment or practitioner labels."""
from copy import deepcopy
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from credit_monitor.evidence import CreditError
from credit_monitor.store import Store
from credit_monitor.term_store import TermService
from credit_monitor.dependencies import GraphService

FIXTURE=Path(__file__).resolve().parents[2]/'evals/fixtures/synthetic-impact'
DAY='2025-06-30';CUTOFF='2027-01-01T00:00:00Z'


class ImpactFixture(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.store=Store(self.root/'store');self.store.import_manifest(FIXTURE/'manifest.json')
        self.terms=TermService(self.store);self.graphs=GraphService(self.store)
        self.proposal=json.loads((FIXTURE/'proposal.json').read_text())
        self.version=self.terms.propose(self.proposal,0,'base');self.version=self.approve(self.version,'base')
        self.before=self.graphs.capture(self.version['version_id'],DAY,CUTOFF,'source_available')

    def approve(self,v,key):
        return self.terms.decide(v['version_id'],v['proposal_hash'],v['revision'],'approve','synthetic_test','Synthetic mechanical fixture only',key,True)

    def changed(self,p,approve=True):
        current=self.terms.get(self.version['version_id'])
        v=self.terms.propose(p,current['revision'],'changed')
        if approve:v=self.approve(v,'changed')
        return self.graphs.capture(v['version_id'],DAY,CUTOFF,'source_available')

    def amendment(self,p,quote=None,missing=False,term_index=2):
        quote=quote or 'Total leverage is defined debt divided by contractual EBITDA.'
        raw=('<html><body><h1>SYNTHETIC AMENDMENT — no real borrower event</h1><p>'+quote+'</p></body></html>').encode()
        (self.root/'amendment.htm').write_bytes(raw)
        manifest=json.loads((FIXTURE/'manifest.json').read_text());doc=manifest['documents'][0]
        doc.update(accession='0000000001-25-000002',filename='amendment.htm',path='amendment.htm',
            source_url='https://www.sec.gov/Archives/edgar/data/1/000000000125000002/amendment.htm',sha256=sha256(raw).hexdigest(),
            role='amendment',filed_date='2025-08-01',predecessors=['0000000001-24-999999' if missing else '0000000001-25-000001'])
        path=self.root/'manifest.json';path.write_text(json.dumps(manifest));self.store.import_manifest(path)
        docs=self.store.documents(p['issuer_id']);p['source_document_ids']=[d['document_id'] for d in docs]
        d=next(d for d in docs if d['accession'].endswith('000002'));text=self.store.text(d);start=text.index(quote)
        p['terms'][term_index]['evidence']=[{'document_id':d['document_id'],'text_sha256':d['text_sha256'],'start_char':start,'end_char':start+len(quote),'quote':quote}]
        return p


class FormulaDependencies(ImpactFixture):
    def test_M01_definition_only_transitive_draft_invalidated(self):
        p=deepcopy(self.proposal);p['terms'][2]['formula']['args'][1]={'op':'sum','args':[{'ref':'ebitda'},{'const':'50000000','unit':'USD'}]}
        p=self.amendment(p,'SYNTHETIC changed definition: total leverage is defined debt divided by the sum of contractual EBITDA and USD 50000000; underlying financial facts are unchanged.')
        after=self.changed(p);report=self.graphs.compare(self.before['graph_id'],after['graph_id'])
        self.assertEqual(report['affected_roots'],['leverage']);self.assertEqual(report['unaffected_roots'],['secondary'])
        self.assertEqual(report['drafts']['leverage']['before']['value']['display_2dp'],'3.00')
        self.assertEqual(report['drafts']['leverage']['after']['value']['display_2dp'],'2.40')
        self.assertTrue(report['drafts']['secondary']['data_hash_retained'])
        self.assertTrue(report['old_whole_review_authority_invalidated'])
        self.assertEqual(report['drafts']['leverage']['minimal_dependency_slice'],['leverage'])
        self.assertIn('definition',report['causes']['leverage'])

    def test_M02_input_value_affects_shared_dependents_even_same_number(self):
        p=deepcopy(self.proposal);p['terms'][0]['value']='700000000';p=self.amendment(p,'SYNTHETIC revised fact: defined debt is USD 700000000 as of June 30, 2025.',term_index=0);after=self.changed(p)
        r=self.graphs.compare(self.before['graph_id'],after['graph_id'])
        self.assertEqual(r['affected_roots'],['leverage','secondary'])
        self.assertFalse(r['drafts']['secondary']['numeric_value_changed'])
        self.assertEqual(r['drafts']['secondary']['unchanged_value_reason'],'dependency_changed_same_numeric_value')
        self.assertEqual(r['drafts']['leverage']['minimal_dependency_slice'],['debt','leverage'])

    def test_M03_same_value_source_change_invalidates_authority(self):
        after=self.changed(self.amendment(deepcopy(self.proposal)))
        r=self.graphs.compare(self.before['graph_id'],after['graph_id'])
        self.assertEqual(r['affected_roots'],['leverage']);self.assertIn('source_revision',r['causes']['leverage'])
        self.assertTrue(r['old_whole_review_authority_invalidated']);self.assertFalse(r['drafts']['leverage']['numeric_value_changed'])
        self.assertEqual(self.graphs.replay(self.before['graph_id'],DAY,CUTOFF,'source_available')['status'],'uncomputed')

    def test_M04_available_before_effective(self):
        p=self.amendment(deepcopy(self.proposal));p['effective_from']='2025-10-01';after=self.changed(p)
        r=self.graphs.replay(after['graph_id'],DAY,'2025-08-03T00:00:00Z','source_available')
        self.assertEqual(r['temporal_state'],'visible_not_yet_effective');self.assertEqual(r['status'],'uncomputed')

    def test_M05_effective_before_available_and_system_known(self):
        after=self.changed(self.amendment(deepcopy(self.proposal)))
        r=self.graphs.replay(after['graph_id'],DAY,'2025-07-31T00:00:00Z','source_available')
        self.assertEqual(r['temporal_state'],'source_unavailable');self.assertEqual(r['status'],'uncomputed')
        r=self.graphs.replay(after['graph_id'],DAY,'2025-08-03T00:00:00Z','system_known')
        self.assertEqual(r['temporal_state'],'not_system_known')

    def test_M06_rejected_review_never_preserves_authority(self):
        v=self.terms.get(self.version['version_id'])
        self.terms.decide(v['version_id'],v['proposal_hash'],v['revision'],'reject','synthetic_test','Synthetic rejection','reject',False)
        after=self.graphs.capture(v['version_id'],DAY,CUTOFF,'source_available')
        r=self.graphs.compare(self.before['graph_id'],after['graph_id'])
        self.assertEqual(r['affected_roots'],[]);self.assertIn('reviewer_approval',r['global_causes'])
        self.assertTrue(r['old_whole_review_authority_invalidated'])
        self.assertEqual(self.graphs.replay(self.before['graph_id'],DAY,CUTOFF,'source_available')['status'],'uncomputed')

    def test_M07_M10_M11_M12_unsafe_graphs_uncomputed(self):
        # Each scenario gets an independent source/store to avoid reset of review history.
        for case in ['cycle','ambiguous','unknown','unapproved']:
            with self.subTest(case=case),TemporaryDirectory() as directory:
                store=Store(Path(directory)/'store');store.import_manifest(FIXTURE/'manifest.json');terms=TermService(store)
                p=deepcopy(self.proposal)
                if case=='cycle':p['terms'][2]['formula']={'op':'divide','args':[{'ref':'leverage'},{'ref':'ebitda'}]};p['terms'][2]['definition_refs']=['leverage','ebitda']
                if case=='ambiguous':p['terms'][2]['unresolved']=['two possible operative definitions']
                if case=='unknown':p['terms'][2]['formula']['args'][1]={'ref':'missing'};p['terms'][2]['definition_refs']=['debt','missing']
                v=terms.propose(p,0,case);g=GraphService(store).capture(v['version_id'],DAY,CUTOFF,'source_available')
                self.assertEqual(g['drafts']['leverage']['status'],'uncomputed')

    def test_M08_missing_predecessor_uncomputed(self):
        p=self.amendment(deepcopy(self.proposal),missing=True);after=self.changed(p,False)
        self.assertEqual(after['drafts']['leverage']['status'],'uncomputed')
        self.assertTrue(any('missing_predecessor' in x for x in after['issues']))

    def test_M09_late_revision_preserves_old_record(self):
        old=self.graphs.get(self.before['graph_id']);p=deepcopy(self.proposal);p['terms'][1]['value']='250000000';p=self.amendment(p,'SYNTHETIC revised fact: contractual EBITDA is USD 250000000 for July 1, 2024 through June 30, 2025.',term_index=1);after=self.changed(p)
        self.assertEqual(self.graphs.get(self.before['graph_id']),old)
        r=self.graphs.replay(after['graph_id'],DAY,'2025-07-31T00:00:00Z','source_available')
        self.assertEqual(r['status'],'uncomputed')

    def test_projection_contains_source_backed_formula_trace(self):
        trace=self.before['drafts']['leverage']['trace']
        self.assertEqual({t['term_id'] for t in trace},{'debt','ebitda','leverage'})
        self.assertTrue(all(t['evidence'] for t in trace))

    def test_superseded_capture_is_not_a_fresh_approved_graph(self):
        p=deepcopy(self.proposal);p['terms'][0]['value']='700000000';self.changed(p)
        with self.assertRaises(CreditError):self.graphs.capture(self.version['version_id'],DAY,CUTOFF,'source_available')

    def test_cross_borrower_comparison_rejected(self):
        p=deepcopy(self.proposal);p['borrower_names']=['Another Synthetic Borrower'];after=self.changed(p)
        with self.assertRaises(CreditError):self.graphs.compare(self.before['graph_id'],after['graph_id'])

    def test_different_replay_context_cannot_masquerade_as_amendment(self):
        other=self.graphs.capture(self.version['version_id'],DAY,'2026-12-01T00:00:00Z','source_available')
        with self.assertRaises(CreditError):self.graphs.compare(self.before['graph_id'],other['graph_id'])

    def test_concurrent_duplicate_capture_commits_one_graph(self):
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(lambda _:GraphService(self.store).capture(self.version['version_id'],DAY,CUTOFF,'source_available'),range(2)))
        self.assertEqual(results[0],results[1]);self.assertEqual(results[0],self.before)

    def test_capture_retry_restart_and_payload_hash(self):
        again=GraphService(Store(self.root/'store')).capture(self.version['version_id'],DAY,CUTOFF,'source_available')
        self.assertEqual(again,self.before)
        with closing(self.store.connect()) as db,db:
            db.execute('UPDATE dependency_graphs SET data=? WHERE id=?',('{}',self.before['graph_id']))
        with self.assertRaises(CreditError):self.graphs.get(self.before['graph_id'])

    def test_superseded_import_and_cross_scope_compare_rejected(self):
        p=deepcopy(self.proposal);p['terms'][0]['value']='700000000';after=self.changed(p)
        # Recapture historical graph is a lookup of immutable data, never new authority.
        r=self.graphs.replay(self.before['graph_id'],DAY,CUTOFF,'source_available')
        self.assertEqual(r['status'],'uncomputed')
        self.assertTrue(any('stale' in x or 'superseded' in x for x in r['issues']))
        self.assertEqual(self.graphs.get(after['graph_id'])['issuer_id'],'0000000001')


if __name__=='__main__':unittest.main()
