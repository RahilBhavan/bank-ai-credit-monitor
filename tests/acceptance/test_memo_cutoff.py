"""Development-exposed TELUS replay. No live model or contract approval."""
import json
import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from credit_monitor.evidence import CreditError, fingerprint
from credit_monitor.memo import MemoService, render_memo
from credit_monitor.memo_export import export_memo, verify_memo
from credit_monitor.published import PublishedService
from credit_monitor.store import Store
from test_published_ratios import FIXTURE

JUNE = '2024-06-01T00:00:00Z'
MAY = '2024-05-08T00:00:00Z'


class MemoCutoff(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.store = Store(self.root / 'store')
        self.service = MemoService(self.store)
        self.pub = PublishedService(self.store)
        self.calc = self.pub.run(FIXTURE / 'manifest.json', JUNE, 'source_available')
        ref = {'kind':'published', 'id':self.calc['calculation_id']}
        self.ctx = dict(schema_version='model-context.v1', issuer_id='0001825155',
                        document_ids=[], calculation_refs=[ref], family_id='component-panel',
                        facility_id='not-operative', request='Inspect component', max_steps=1)
        self.proposal = dict(claims=[dict(kind='observation', text='Inspect leverage',
                             evidence=[], contrary_evidence=[], calculation_refs=[ref])], unresolved=[])

    def test_reuse(self):
        for cutoff, mode in [(MAY,'source_available'), (JUNE,'system_known')]:
            with self.subTest(mode=mode), self.assertRaises(CreditError):
                self.service.create(self.ctx, self.proposal, cutoff, mode)

    def test_source_loss(self):
        v = self.service.create(self.ctx, self.proposal, JUNE, 'source_available')
        key = v['memo_id']
        blob = self.store.blobs / self.calc['input_hash']
        blob.unlink()
        for state in ['missing','changed']:
            if state == 'changed':
                blob.write_bytes(b'changed')
            for call in [lambda: self.pub.get(self.calc['calculation_id']),
                         lambda: self.service.get(key),
                         lambda: self.service.change(key,0,'review_claim',dict(
                             claim_id=v['body']['claims'][0]['claim_id'],decision='approved',reason='test')),
                         lambda: export_memo(self.store,key,self.root/'invalid')]:
                with self.subTest(state=state), self.assertRaises(CreditError):
                    call()
        self.assertEqual(len(self.service.history(key)),1)

    def test_review_event_per_revision(self):
        draft = self.service.from_published(self.calc['calculation_id'], JUNE, 'source_available')
        key = draft['memo_id']
        self.service.change(key, 0, 'review_claim', dict(
            claim_id=draft['body']['claims'][0]['claim_id'], decision='approved', reason='test'))
        out = self.root / 'bundle'
        export_memo(self.store, key, out)
        self.assertEqual(verify_memo(out)['revision'], 1)
        packet = json.loads((out/'memo.json').read_text())
        manifest = json.loads((out/'manifest.json').read_text())
        first, last = packet['review_history']
        for events in ([], [first], [last], [first, first], [last, first], [first, last, last]):
            packet['review_history'] = events
            (out/'memo.json').write_text(json.dumps(packet))
            manifest['files']['memo.json'] = sha256((out/'memo.json').read_bytes()).hexdigest()
            (out/'manifest.json').write_text(json.dumps(manifest))
            with self.subTest(revisions=[e['revision'] for e in events]), self.assertRaises(CreditError):
                verify_memo(out)

    def test_revision_cannot_invent_review(self):
        draft = self.service.from_published(self.calc['calculation_id'], JUNE, 'source_available')
        key = draft['memo_id']
        self.service.change(key, 0, 'review_claim', dict(
            claim_id=draft['body']['claims'][0]['claim_id'], decision='approved', reason='test'))
        out = self.root/'transitions'
        export_memo(self.store, key, out)
        original = (out/'memo.json').read_text()
        manifest = json.loads((out/'manifest.json').read_text())
        for change in ('subject','new_claim','disposition','refresh'):
            packet = json.loads(original)
            view = packet['view']
            body = view['body']
            event = packet['review_history'][-1]
            if change == 'subject':
                body['claims'][0]['review_subject'] = 'Credit Committee'
            elif change == 'new_claim':
                body['claims'].append(body['claims'][0])
            elif change == 'disposition':
                body['open_items'][0].update(disposition='investigate', reason='test')
            else:
                event['action'] = 'refresh_sources'
            view['body_hash'] = event['body_hash'] = fingerprint(body)
            packet['versions'][-1].update(body=body, body_hash=view['body_hash'])
            (out/'memo.json').write_text(json.dumps(packet))
            (out/'memo.md').write_text(render_memo(view))
            for file in manifest['files']:
                manifest['files'][file] = sha256((out/file).read_bytes()).hexdigest()
            (out/'manifest.json').write_text(json.dumps(manifest))
            with self.subTest(change=change), self.assertRaises(CreditError):
                verify_memo(out)

    def test_unearned_status(self):
        draft = self.service.from_published(self.calc['calculation_id'], JUNE, 'source_available')
        out = self.root/'status'
        export_memo(self.store, draft['memo_id'], out)
        manifest = json.loads((out/'manifest.json').read_text())
        original = (out/'memo.json').read_text()
        for field, value in [('status','reviewed'), ('status','approved by committee'),
                             ('human_validation','complete')]:
            packet = json.loads(original)
            view = packet['view']
            view[field] = value
            (out/'memo.json').write_text(json.dumps(packet))
            (out/'memo.md').write_text(render_memo(view))
            for file in manifest['files']:
                manifest['files'][file] = sha256((out/file).read_bytes()).hexdigest()
            (out/'manifest.json').write_text(json.dumps(manifest))
            with self.subTest(field=field, value=value), self.assertRaises(CreditError):
                verify_memo(out)

    def test_unsupported_review_metadata(self):
        draft = self.service.from_published(self.calc['calculation_id'], JUNE, 'source_available')
        out = self.root/'metadata'
        export_memo(self.store, draft['memo_id'], out)
        manifest = json.loads((out/'manifest.json').read_text())
        original = (out/'memo.json').read_text()
        for target, field, value in [
            ('context','committee_status','approved'), ('body','notice','Independently validated'),
            ('payload','human_validation','approved'), ('body','committee_status','approved'),
            ('version','human_validation','approved'), ('receipt','validation','approved'),
            ('ingestion','human_validation','approved'), ('calc','human_validation','complete'), ('view','committee_status','approved'),
            ('event','action','committee_approved'), ('event','subject','Credit Committee'),
            ('packet','evidence_meaning','verified'), ('claim','review_state','approved'),
            ('claim','review_state','committee_approved'), ('item','disposition','approved')]:
            packet = json.loads(original)
            view = packet['view']
            body = view['body']
            event = packet['review_history'][0]
            targets = dict(body=body, context=body['context'], payload=packet['calculation_receipts'][0]['payload'],
                           version=packet['versions'][0], receipt=packet['calculation_receipts'][0],
                           ingestion=packet['ingested_at'], calc=next(iter(view['calculations'].values())), view=view,
                           event=event, packet=packet, claim=body['claims'][0], item=body['open_items'][0])
            targets[target][field] = value
            view['memo_id'] = view['body_hash'] = event['body_hash'] = fingerprint(body)
            packet['versions'][0].update(body=body, body_hash=view['body_hash'])
            (out/'memo.json').write_text(json.dumps(packet))
            (out/'memo.md').write_text(render_memo(view))
            for file in manifest['files']:
                manifest['files'][file] = sha256((out/file).read_bytes()).hexdigest()
            (out/'manifest.json').write_text(json.dumps(manifest))
            with self.subTest(target=target, field=field), self.assertRaises(CreditError):
                verify_memo(out)

    def test_offline_rebound(self):
        v = self.service.create(self.ctx,self.proposal,JUNE,'source_available')
        for field, value in [('as_of',MAY),('mode','system_known')]:
            out = self.root / field
            export_memo(self.store,v['memo_id'],out)
            self.assertEqual(verify_memo(out)['status'],'verified')
            packet = json.loads((out/'memo.json').read_text())
            view = packet['view']
            view['body'][field] = value
            view['body_hash'] = fingerprint(view['body'])
            view['memo_id'] = view['body_hash']
            packet['versions'][0].update(body=view['body'],body_hash=view['body_hash'])
            packet['review_history'][0]['body_hash'] = view['body_hash']
            (out/'memo.json').write_text(json.dumps(packet))
            (out/'memo.md').write_text(render_memo(view))
            manifest = json.loads((out/'manifest.json').read_text())
            for file in manifest['files']:
                manifest['files'][file] = sha256((out/file).read_bytes()).hexdigest()
            (out/'manifest.json').write_text(json.dumps(manifest))
            with self.subTest(field=field), self.assertRaises(CreditError):
                verify_memo(out)

    def test_draft_and_ingestion_change(self):
        from contextlib import closing
        future = '2099-01-01T00:00:00Z'
        record = self.pub.run(FIXTURE/'manifest.json',future,'system_known')
        draft = self.service.from_published(record['calculation_id'],future,'system_known')
        self.assertEqual(draft['status'],'draft')
        self.assertIn('headroom remain uncomputed',render_memo(draft))
        self.assertEqual(len(draft['body']['open_items']),3)
        with closing(self.store.connect()) as db, db:
            db.execute("UPDATE published_inputs SET ingested_at='2100-01-01T00:00:00Z'")
        with self.assertRaises(CreditError):
            self.service.get(draft['memo_id'])
        with self.assertRaises(CreditError):
            self.pub.get(record['calculation_id'])

    def test_publication_cannot_approve_compliance(self):
        self.proposal['claims'][0]['text'] = 'The borrower is compliant.'
        draft = self.service.create(self.ctx,self.proposal,JUNE,'source_available')
        def approve(view):
            return self.service.change(view['memo_id'],0,'review_claim',dict(
                claim_id=view['body']['claims'][0]['claim_id'],decision='approved',reason='Test only'))
        with self.assertRaises(CreditError):
            approve(draft)
        good = self.service.from_published(self.calc['calculation_id'],JUNE,'source_available')
        reviewed = approve(good)
        self.assertEqual(reviewed['status'],'draft')
        out = self.root / 'review'
        export_memo(self.store, reviewed['memo_id'],out)
        self.assertEqual(verify_memo(out)['calculation_receipts'],1)

    def test_legacy_memo_cannot_display_approve_or_export(self):
        from contextlib import closing
        draft = self.service.from_published(self.calc['calculation_id'],JUNE,'source_available')
        body = draft['body']
        body['as_of'] = MAY
        key = fingerprint(body)
        with closing(self.store.connect()) as db, db:
            db.execute('INSERT INTO memos VALUES(?,0)',(key,))
            self.service.write_version(db,key,0,body,'created')
        with self.assertRaises(CreditError):
            self.service.get(key)
        with self.assertRaises(CreditError):
            self.service.change(key,0,'review_claim',dict(
                claim_id=body['claims'][0]['claim_id'],decision='approved',reason='Test only'))
        with self.assertRaises(CreditError):
            export_memo(self.store,key,self.root/'legacy')
        self.assertEqual(len(self.service.history(key)),1)

    def test_document_capture_does_not_replace_ingestion(self):
        from contextlib import closing
        from test_formula_dependencies import FIXTURE as synthetic
        ids = self.store.import_manifest(synthetic/'manifest.json')['document_ids']
        meta = json.loads((synthetic/'manifest.json').read_text())
        context = dict(self.ctx,issuer_id=meta['issuer']['cik'],family_id=meta['family_id'],
                       document_ids=ids,calculation_refs=[])
        proposal = dict(claims=[],unresolved=['Synthetic document ingestion check'])
        cutoff = '2099-01-01T00:00:00Z'
        draft = self.service.create(context,proposal,cutoff,'system_known')
        out = self.root/'documents'
        export_memo(self.store,draft['memo_id'],out)
        self.assertEqual(verify_memo(out)['status'],'verified')
        with closing(self.store.connect()) as db, db:
            db.execute("UPDATE events SET recorded_at='2100-01-01T00:00:00Z' WHERE kind='document_imported'")
        with self.assertRaises(CreditError):
            self.service.get(draft['memo_id'])
        with self.assertRaises(CreditError):
            self.service.create(context,proposal,cutoff,'system_known')
