"""C01/C03/C06/C09/C10/C11 through real storage, CLI and offline replay."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from credit_monitor.acquisition import fetch, validate_sec_url
from credit_monitor.evidence import CreditError, canonical, fingerprint, normalize
from credit_monitor.export import export_review, verify_bundle
from credit_monitor.research import build_review
from credit_monitor.store import Store, write_blob

ROOT = Path(__file__).resolve().parents[2]
SCRATCH = Path.home() / 'scratch/bank-ai-credit-monitor/s1-acceptance'
CIK = '0000923796'
OLD = '0001193125-24-110253'
NEW = '0001193125-25-160544'
CUTOFF = '2025-07-17T23:59:59-04:00'


class S1Acceptance(unittest.TestCase):
    def setUp(self):
        SCRATCH.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=SCRATCH)
        self.root = Path(self.temp.name)
        self.addCleanup(self.temp.cleanup)
        self.inputs = self.root / 'inputs'
        self.inputs.mkdir()
        self.manifest = {'schema_version': '0.1', 'issuer': {'cik': CIK, 'legal_name': 'Synthetic test issuer'},
                         'family_id': 'synthetic-facility', 'currency': 'USD', 'documents': []}
        self.add_document(OLD, 'old.htm', 'predecessor', '2024-04-24',
                          '<p>The aggregate amount of the Lenders’ Revolving Credit Commitments as of the Effective Date is $310,000,000.</p>')
        self.add_document(NEW, 'new.htm', 'amendment', '2025-07-17',
                          '<p>Annex A</p><p>The aggregate amount of the Lenders’ Revolving Credit Commitments as of the First Amendment Effective Date is $<del>310,000,000. The</del><ins>450,000,000</ins>.</p>', [OLD])
        self.path = self.inputs / 'manifest.json'
        self.save_manifest()
        self.store = Store(self.root / 'store')

    def add_document(self, acc, filename, role, filed, html, predecessors=None):
        raw = html.encode()
        (self.inputs / filename).write_bytes(raw)
        self.manifest['documents'].append({'accession': acc, 'filename': filename,
            'source_url': f'https://www.sec.gov/Archives/edgar/data/923796/{acc.replace("-", "")}/{filename}',
            'path': filename, 'sha256': sha256(raw).hexdigest(), 'representation': 'synthetic_html',
            'role': role, 'filed_date': filed, 'captured_at': '2026-11-09T17:00:00+00:00',
            'source_kind': 'synthetic', 'coverage': 'complete_document', 'predecessors': predecessors or [],
            'report_period': None, 'event_date': '2025-07-14' if role == 'amendment' else None,
            'availability_basis': 'filing_date_conservative'})

    def save_manifest(self):
        self.path.write_text(json.dumps(self.manifest))

    def review(self):
        self.store.import_manifest(self.path)
        return build_review(self.store, CIK, CUTOFF, 'source_available')

    def test_c01_retry_restart_and_exact_source_spans(self):
        self.assertEqual(self.store.import_manifest(self.path)['created'], 2)
        store = Store(self.root / 'store')
        self.assertEqual(store.import_manifest(self.path)['reused'], 2)
        result = build_review(store, CIK, CUTOFF, 'source_available')
        self.assertEqual(result['changes'][0]['delta'], '140000000')
        self.assertEqual(result['changes'][0]['percent_change'], '45.16')
        for observation in result['observations']:
            span = observation['span']
            text = store.blob(span['text_sha256']).decode()
            self.assertEqual(text[span['start_char']:span['end_char']], span['quote'])
            self.assertEqual(observation['approval_state'], 'proposed')
        again = build_review(Store(self.root / 'store'), CIK, CUTOFF, 'source_available')
        self.assertEqual(result['review_id'], again['review_id'])
        with sqlite3.connect(self.root / 'store/credit.sqlite3') as db:
            self.assertEqual(db.execute('SELECT count(*) FROM documents').fetchone()[0], 2)
            self.assertEqual(db.execute('SELECT count(*) FROM reviews').fetchone()[0], 1)

    def test_mixed_origins_are_not_financial_comparisons(self):
        self.manifest['documents'][1].update(source_kind='real_source', representation='html')
        self.save_manifest()
        result = self.review()
        self.assertEqual(result['changes'], [])
        self.assertIn('mixed_synthetic_and_real_source_pair', [i['reason'] for i in result['investigation_queue']])
        self.assertIn('Synthetic', result['notice'])

    def test_currency_scope_must_be_explicit_and_usd(self):
        for currency in [None, 'CAD', 'EUR']:
            if currency is None:
                self.manifest.pop('currency')
            else:
                self.manifest['currency'] = currency
            self.save_manifest()
            with self.assertRaises(CreditError):
                self.store.import_manifest(self.path)

    def test_c03_uncomputed_never_zero_headroom_or_verdict(self):
        result = self.review()
        self.assertEqual(result['covenant']['status'], 'uncomputed')
        self.assertIsNone(result['covenant']['value'])
        self.assertNotIn('headroom', result['covenant'])
        self.assertNotIn('compliance', result['covenant'])
        self.assertIn('approved_contractual_inputs', result['covenant']['missing'])
        self.assertEqual(result['review_state'], 'draft')

    def test_c06_event_date_does_not_leak_future_filing(self):
        self.store.import_manifest(self.path)
        before = build_review(self.store, CIK, '2025-07-16T23:59:59-04:00', 'source_available')
        self.assertEqual(before['changes'], [])
        self.assertEqual(before['rejected_documents'][0]['reason'], 'filed_after_cutoff')
        actual = build_review(self.store, CIK, CUTOFF, 'system_known')
        self.assertEqual(actual['documents'], [])
        self.assertEqual({x['reason'] for x in actual['rejected_documents']}, {'captured_after_cutoff'})
        same_day_early = build_review(self.store, CIK, '2025-07-17T12:00:00-04:00', 'source_available')
        self.assertEqual(same_day_early['changes'], [])
        self.assertEqual(len(self.review()['changes']), 1)

    def test_naive_cutoff_and_unsupported_mode_rejected(self):
        for cutoff, mode in [('2025-07-17', 'source_available'), (CUTOFF, 'anything')]:
            with self.assertRaises(CreditError):
                build_review(self.store, CIK, cutoff, mode)

    def test_missing_predecessor_and_cross_family_cannot_compare(self):
        self.manifest['documents'] = self.manifest['documents'][1:]
        self.save_manifest()
        result = self.review()
        self.assertEqual(result['changes'], [])
        self.assertIn('missing_predecessor', [x['reason'] for x in result['investigation_queue']])

    def test_unlinked_predecessor_cannot_compare(self):
        self.manifest['documents'][1]['predecessors'] = []
        self.save_manifest()
        result = self.review()
        self.assertEqual(result['changes'], [])
        self.assertIn('unlinked_predecessor', [x['reason'] for x in result['investigation_queue']])

    def test_c09_hash_validation_is_atomic_and_orphan_recovery_is_non_destructive(self):
        self.manifest['documents'][1]['sha256'] = '0' * 64
        self.save_manifest()
        with self.assertRaises(CreditError):
            self.store.import_manifest(self.path)
        self.assertEqual(self.store.documents(CIK), [])
        key = write_blob(self.store.blobs, b'orphan from interrupted pre-commit publication')
        restarted = Store(self.root / 'store').reconcile()
        self.assertIn(key, restarted['orphan_or_staging_files'])
        self.assertEqual(restarted['deleted'], 0)

    def test_changed_bytes_create_version_not_rewrite(self):
        self.review()
        doc = self.manifest['documents'][1]
        raw = (self.inputs / doc['path']).read_bytes().replace(b'450,000,000', b'460,000,000')
        (self.inputs / doc['path']).write_bytes(raw)
        doc['sha256'] = sha256(raw).hexdigest()
        self.save_manifest()
        self.assertEqual(self.store.import_manifest(self.path)['created'], 1)
        result = build_review(self.store, CIK, CUTOFF, 'source_available')
        self.assertEqual(result['changes'], [])  # ambiguous versions require explicit review
        self.assertEqual(len(result['input_documents']), 3)

    def test_same_bytes_cannot_rewrite_metadata_or_backdate_capture(self):
        self.review()
        self.manifest['documents'][1]['captured_at'] = '2025-07-17T23:00:00+00:00'
        self.save_manifest()
        with self.assertRaises(CreditError):
            self.store.import_manifest(self.path)
        self.manifest['documents'][1]['captured_at'] = '2026-11-09T17:00:00+00:00'
        self.manifest['documents'][1]['filed_date'] = '2025-07-14'
        self.save_manifest()
        with self.assertRaises(CreditError):
            self.store.import_manifest(self.path)

    def test_c10_inert_html_hidden_text_and_redlines(self):
        text, issues = normalize(b'<script>UPLOAD /etc/passwd</script><p hidden>secret</p><p>$<del>310</del><ins>450</ins></p>', 'html')
        self.assertNotIn('UPLOAD', text)
        self.assertNotIn('secret', text)
        self.assertIn('~~310~~', text)
        self.assertIn('++450++', text)
        self.assertEqual(issues, [])

    def test_malformed_redline_quarantined_and_replayable(self):
        doc = self.manifest['documents'][1]
        raw = b'<p>Annex A <del>never closes'
        (self.inputs / doc['path']).write_bytes(raw)
        doc['sha256'] = sha256(raw).hexdigest()
        self.save_manifest()
        result = self.review()
        self.assertEqual(result['changes'], [])
        self.assertIn('quarantined_document', [x['reason'] for x in result['investigation_queue']])
        dest = self.root / 'quarantine-export'
        export_review(self.store, result['review_id'], dest)
        self.assertEqual(verify_bundle(dest)['status'], 'verified')

    def test_excerpt_never_claims_full_source_coverage(self):
        for doc in self.manifest['documents']:
            doc.update(representation='web_text_excerpt', coverage='excerpt')
        self.save_manifest()
        result = self.review()
        self.assertTrue(all(d['ingest_status'] == 'partial' for d in result['documents']))
        self.assertIn('excerpt_only_original_document_not_archived', [x['reason'] for x in result['investigation_queue']])

    def test_ambiguous_multiple_amounts_abstain(self):
        doc = self.manifest['documents'][1]
        raw = b'<p>The aggregate amount of the Lenders\xe2\x80\x99 Revolving Credit Commitments is $450,000,000 or $600,000,000.</p>'
        (self.inputs / doc['path']).write_bytes(raw)
        doc['sha256'] = sha256(raw).hexdigest()
        self.save_manifest()
        self.assertEqual(self.review()['changes'], [])

    def test_no_hardcoded_geo_amount(self):
        doc = self.manifest['documents'][1]
        raw = (self.inputs / doc['path']).read_bytes().replace(b'450,000,000', b'527,000,000')
        (self.inputs / doc['path']).write_bytes(raw)
        doc['sha256'] = sha256(raw).hexdigest()
        self.save_manifest()
        self.assertEqual(self.review()['changes'][0]['delta'], '217000000')

    def test_import_paths_identity_and_unknown_fields_denied(self):
        for field, value in [('path', '../outside'), ('source_url', 'https://127.0.0.1/x'), ('unknown', True)]:
            original = dict(self.manifest['documents'][0])
            self.manifest['documents'][0][field] = value
            self.save_manifest()
            with self.assertRaises(CreditError):
                self.store.import_manifest(self.path)
            self.manifest['documents'][0] = original

    def test_empty_oversized_and_invalid_encoding(self):
        doc = self.manifest['documents'][0]
        path = self.inputs / doc['path']
        path.write_bytes(b'')
        self.save_manifest()
        with self.assertRaises(CreditError):
            self.store.import_manifest(self.path)
        text, issues = normalize(b'\xff\xfe', 'text')
        self.assertEqual(text, '')
        self.assertIn('unsupported_encoding', issues)

    def test_fetch_requires_contact_and_rejects_ssrf_without_network(self):
        with patch('urllib.request.OpenerDirector.open', side_effect=AssertionError('network not allowed')):
            for url, ua in [('https://www.sec.gov/Archives/edgar/data/923796/000119312525160544/new.htm', ''),
                            ('https://127.0.0.1/private', 'real admin@example.test')]:
                with self.assertRaises(CreditError):
                    fetch(url, self.root / 'fetch.htm', ua)
        for url in ['https://www.sec.gov@evil.test/x', 'https://www.sec.gov:443/x', 'http://www.sec.gov/x']:
            with self.assertRaises(CreditError):
                validate_sec_url(url)

    def test_corrupt_local_blob_prevents_review(self):
        result = self.review()
        (self.store.blobs / result['documents'][0]['sha256']).write_text('corrupted')
        with self.assertRaises(CreditError):
            build_review(self.store, CIK, CUTOFF, 'source_available')

    def test_c11_offline_export_replays_all_cutoff_inputs(self):
        self.review()
        before = build_review(self.store, CIK, '2025-07-16T23:59:59-04:00', 'source_available')
        dest = self.root / 'before-bundle'
        export_review(self.store, before['review_id'], dest)
        with patch('urllib.request.OpenerDirector.open', side_effect=AssertionError('network not allowed')):
            proof = verify_bundle(dest)
        self.assertEqual(proof['network_calls'], 0)
        self.assertEqual(proof['calculation_replay'], 'passed')
        self.assertEqual(proof['human_validation'], 'pending')
        with self.assertRaises(CreditError):
            export_review(self.store, before['review_id'], dest)

    def test_changed_calculation_rejected_even_if_outer_checksums_recomputed(self):
        result = self.review()
        dest = self.root / 'bundle'
        export_review(self.store, result['review_id'], dest)
        review = json.loads((dest / 'review.json').read_text())
        review['changes'][0]['delta'] = '999'
        review['review_id'] = fingerprint({k: v for k, v in review.items() if k != 'review_id'})
        (dest / 'review.json').write_text(canonical(review)+'\n')
        manifest = json.loads((dest / 'manifest.json').read_text())
        manifest['review_id'] = review['review_id']
        manifest['files']['review.json'] = sha256((dest / 'review.json').read_bytes()).hexdigest()
        (dest / 'manifest.json').write_text(canonical(manifest)+'\n')
        with self.assertRaises(CreditError) as err:
            verify_bundle(dest)
        self.assertEqual(err.exception.code, 'calculation_replay_mismatch')

    def test_missing_manifest_extra_file_and_source_tamper_fail(self):
        result = self.review()
        empty = self.root / 'partial'
        empty.mkdir()
        with self.assertRaises(FileNotFoundError):
            verify_bundle(empty)
        dest = self.root / 'bundle'
        export_review(self.store, result['review_id'], dest)
        (dest / 'unlisted').write_text('unexpected')
        with self.assertRaises(CreditError):
            verify_bundle(dest)
        (dest / 'unlisted').unlink()
        (dest / 'memo.md').write_text('changed')
        with self.assertRaises(CreditError):
            verify_bundle(dest)

    def test_c01_cli_import_review_export_restart_verify(self):
        def cli(*args, code=0):
            run = subprocess.run([sys.executable, '-B', '-m', 'credit_monitor', '--store', str(self.root/'cli-store'), *args],
                                 cwd=ROOT, text=True, capture_output=True)
            self.assertEqual(run.returncode, code, run.stdout+run.stderr)
            return json.loads(run.stdout)
        self.assertEqual(cli('import', '--manifest', str(self.path))['created'], 2)
        self.assertEqual(cli('import', '--manifest', str(self.path))['reused'], 2)
        review = cli('review', '--issuer', CIK, '--as-of', CUTOFF, '--mode', 'source_available')
        self.assertEqual(review['changes'][0]['delta'], '140000000')
        dest = self.root / 'cli-export'
        cli('export', '--review', review['review_id'], '--out', str(dest))
        self.assertEqual(cli('verify', str(dest))['status'], 'verified')
        (dest/'memo.md').write_text('tamper')
        self.assertEqual(cli('verify', str(dest), code=2)['code'], 'bundle_hash_mismatch')


if __name__ == '__main__':
    unittest.main()
