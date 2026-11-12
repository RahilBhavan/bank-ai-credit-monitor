"""Immutable content-addressed evidence plus transactional, versioned metadata."""
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import tempfile
from .evidence import (CreditError, MAX_DOCUMENT, PARSER_VERSION, availability, canonical,
                       fingerprint, local_file, normalize, now, read_json, validate_manifest)


def write_blob(directory, raw):
    key = sha256(raw).hexdigest()
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / key
    if target.exists():
        if target.is_symlink() or sha256(target.read_bytes()).hexdigest() != key:
            raise CreditError('corrupt_blob', 'Stored blob differs from its content address')
        return key
    fd, name = tempfile.mkstemp(prefix='.staging-', dir=directory)
    try:
        with os.fdopen(fd, 'wb') as handle:
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
        # link publishes once; never overwrite a racing writer's blob.
        try:
            os.link(name, target)
        except FileExistsError:
            if target.is_symlink() or sha256(target.read_bytes()).hexdigest() != key:
                raise CreditError('corrupt_blob', 'Concurrent blob publication mismatch')
    finally:
        os.unlink(name)
    parent_fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(parent_fd)
    finally:
        os.close(parent_fd)
    return key


class Store:
    def __init__(self, directory):
        self.directory = Path(directory).resolve()
        self.directory.mkdir(parents=True, exist_ok=True)
        self.blobs = self.directory / 'blobs'
        with closing(self.connect()) as db:
            db.executescript('''
                CREATE TABLE IF NOT EXISTS issuers(cik TEXT PRIMARY KEY, name TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS documents(
                    id TEXT PRIMARY KEY, cik TEXT NOT NULL REFERENCES issuers(cik),
                    accession TEXT NOT NULL, filename TEXT NOT NULL, raw_sha256 TEXT NOT NULL,
                    representation TEXT NOT NULL, data TEXT NOT NULL,
                    UNIQUE(cik, accession, filename, raw_sha256, representation));
                CREATE TABLE IF NOT EXISTS reviews(id TEXT PRIMARY KEY, data TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, kind TEXT NOT NULL,
                    resource_id TEXT NOT NULL, recorded_at TEXT NOT NULL, data TEXT NOT NULL);
            ''')

    def connect(self):
        db = sqlite3.connect(self.directory / 'credit.sqlite3', timeout=10)
        db.execute('PRAGMA foreign_keys=ON')
        db.execute('PRAGMA synchronous=FULL')
        return db

    def blob(self, key):
        if not isinstance(key, str) or len(key) != 64 or any(c not in '0123456789abcdef' for c in key):
            raise CreditError('invalid_blob_id', 'Expected SHA-256 blob identifier')
        path = self.blobs / key
        if path.is_symlink() or not path.is_file():
            raise CreditError('corrupt_blob', 'Missing or linked blob')
        raw = path.read_bytes()
        if sha256(raw).hexdigest() != key:
            raise CreditError('corrupt_blob', 'Evidence checksum mismatch')
        return raw

    def import_manifest(self, path):
        path = Path(path).resolve()
        manifest = validate_manifest(read_json(path))
        prepared = []
        # Validate/hash every input before committing any document metadata.
        for source in manifest['documents']:
            file = local_file(path.parent, source['path'])
            if not file.is_file() or not 0 < file.stat().st_size <= MAX_DOCUMENT:
                raise CreditError('source_missing_or_oversized', 'Import needs nonempty bounded files')
            raw = file.read_bytes()
            if sha256(raw).hexdigest() != source['sha256']:
                raise CreditError('source_hash_mismatch', 'Imported source differs from manifest')
            text, problems = normalize(raw, source['representation'])
            record = {k: v for k, v in source.items() if k != 'path'}
            record.update(issuer_id=manifest['issuer']['cik'], issuer_name=manifest['issuer']['legal_name'],
                          family_id=manifest['family_id'], currency=manifest['currency'], parser_version=PARSER_VERSION,
                          text_sha256=sha256(text.encode()).hexdigest(),
                          available_upper_bound=availability(source).isoformat(), metadata_origin='operator_manifest',
                          ingest_status='quarantined' if problems else ('partial' if source['coverage'] == 'excerpt' else 'ready'),
                          parse_issues=problems, approval_state='unreviewed', effectiveness_status='unknown')
            key = [record[k] for k in ['issuer_id', 'accession', 'filename', 'sha256', 'representation']]
            record['document_id'] = fingerprint(key)
            prepared.append((record, raw, text))
        ids = []
        created = 0
        with closing(self.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            issuer = manifest['issuer']
            existing = db.execute('SELECT name FROM issuers WHERE cik=?', (issuer['cik'],)).fetchone()
            if existing and existing[0] != issuer['legal_name']:
                raise CreditError('identity_conflict', 'Issuer legal-name change requires explicit identity review')
            db.execute('INSERT OR IGNORE INTO issuers VALUES (?,?)', (issuer['cik'], issuer['legal_name']))
            for record, raw, text in prepared:
                old = db.execute('SELECT data FROM documents WHERE id=?', (record['document_id'],)).fetchone()
                if old:
                    old = json.loads(old[0])
                    # Keep original capture; a later recapture must not rewrite time history.
                    comparable = lambda d: {k: v for k, v in d.items() if k != 'captured_at'}
                    if comparable(old) != comparable(record):
                        raise CreditError('metadata_conflict', 'Same source bytes have conflicting metadata')
                    if old['captured_at'] != record['captured_at']:
                        from .evidence import timestamp
                        if timestamp(record['captured_at']) < timestamp(old['captured_at']):
                            raise CreditError('capture_history_conflict', 'Cannot backdate the first recorded capture')
                    self.blob(old['sha256'])
                    self.blob(old['text_sha256'])
                else:
                    write_blob(self.blobs, raw)
                    write_blob(self.blobs, text.encode())
                    db.execute('INSERT INTO documents VALUES (?,?,?,?,?,?,?)',
                               (record['document_id'], record['issuer_id'], record['accession'], record['filename'],
                                record['sha256'], record['representation'], canonical(record)))
                    db.execute('INSERT INTO events(kind,resource_id,recorded_at,data) VALUES (?,?,?,?)',
                               ('document_imported', record['document_id'], now(), canonical({'manifest_hash': fingerprint(manifest)})))
                    created += 1
                ids.append(record['document_id'])
        return {'status': 'imported', 'created': created, 'reused': len(ids)-created, 'document_ids': ids,
                'coverage': {d['document_id']: d['ingest_status'] for d, _, _ in prepared}}

    def documents(self, cik):
        with closing(self.connect()) as db:
            rows = db.execute('SELECT data FROM documents WHERE cik=? ORDER BY accession,filename,id', (cik,)).fetchall()
        records = [json.loads(r[0]) for r in rows]
        for doc in records:
            self.blob(doc['sha256'])
            self.blob(doc['text_sha256'])
        return records

    def text(self, doc):
        return self.blob(doc['text_sha256']).decode()

    def save_review(self, review):
        review_id = fingerprint(review)
        with closing(self.connect()) as db, db:
            result = db.execute('INSERT OR IGNORE INTO reviews VALUES (?,?)', (review_id, canonical(review)))
            if result.rowcount:
                db.execute('INSERT INTO events(kind,resource_id,recorded_at,data) VALUES (?,?,?,?)',
                           ('draft_review_created', review_id, now(), canonical({'revision': 1})))
        return {'review_id': review_id, **review}

    def review(self, review_id):
        with closing(self.connect()) as db:
            row = db.execute('SELECT data FROM reviews WHERE id=?', (review_id,)).fetchone()
        if not row:
            raise CreditError('review_not_found', 'No local review with that ID')
        return {'review_id': review_id, **json.loads(row[0])}

    def reconcile(self):
        with closing(self.connect()) as db:
            records = [json.loads(r[0]) for r in db.execute('SELECT data FROM documents')]
        expected = {d[k] for d in records for k in ['sha256', 'text_sha256']}
        for key in expected:
            self.blob(key)
        present = {p.name for p in self.blobs.iterdir()} if self.blobs.exists() else set()
        return {'status': 'verified', 'referenced_blobs': len(expected),
                'orphan_or_staging_files': sorted(present-expected), 'deleted': 0}
