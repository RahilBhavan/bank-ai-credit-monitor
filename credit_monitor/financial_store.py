"""Append-only accounting batches and immutable calculation history in the local ledger."""
from contextlib import closing
import json
from .evidence import CreditError, canonical, fingerprint, now
from .financial import calculate, validate_batch
from .metrics_adapter import load_pinned
from .store import write_blob


class FinancialService:
    def __init__(self, store):
        self.store = store
        with closing(store.connect()) as db:
            db.executescript('''
                CREATE TABLE IF NOT EXISTS accounting_batches(
                    id TEXT PRIMARY KEY, ingested_at TEXT NOT NULL, blob TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS accounting_calculations(
                    id TEXT PRIMARY KEY, created_at TEXT NOT NULL, data TEXT NOT NULL);
            ''')

    def import_synthetic(self, batch):
        return self._import(validate_batch(batch), {})

    def import_metrics(self, root):
        batch, sources = load_pinned(root)
        return self._import(batch, sources)

    def _import(self, batch, sources):
        # Sources are content-addressed first, then a transaction publishes batch metadata.
        # A failed transaction can leave recoverable orphan blobs, never a partial batch.
        references = {name:write_blob(self.store.blobs,raw) for name,raw in sources.items()}
        payload = {'batch':batch,'source_blobs':references}
        blob = write_blob(self.store.blobs,canonical(payload).encode())
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            old = db.execute('SELECT ingested_at,blob FROM accounting_batches WHERE id=?',(blob,)).fetchone()
            if old:
                return {'batch_id':blob,'status':'already_imported','ingested_at':old[0]}
            stamp = now()
            db.execute('INSERT INTO accounting_batches VALUES(?,?,?)',(blob,stamp,blob))
            return {'batch_id':blob,'status':'imported','ingested_at':stamp,'facts':len(batch['facts'])}

    def _payload(self, blob):
        path = self.store.blobs/blob
        if not path.is_file() or path.is_symlink():
            raise CreditError('corrupt_accounting_source','Accounting evidence missing')
        raw = path.read_bytes()
        from hashlib import sha256
        if sha256(raw).hexdigest() != blob:
            raise CreditError('corrupt_accounting_source','Accounting evidence hash mismatch')
        return raw

    def records(self):
        with closing(self.store.connect()) as db:
            batches = db.execute('SELECT id,ingested_at,blob FROM accounting_batches ORDER BY id').fetchall()
        records = []
        for batch_id,stamp,blob in batches:
            payload = json.loads(self._payload(blob))
            for source_hash in payload['source_blobs'].values():
                self._payload(source_hash)
            b = payload['batch']
            for row in b['facts']:
                record = {**row,'batch_id':batch_id,'source_kind':b['source_kind'],
                          'ingested_at':stamp,'upstream_captured_at':b.get('upstream_captured_at')}
                records.append({**record,'fact_id':fingerprint(record)})
        return records

    def calculate(self, issuer, start, end, as_of, mode, source_kind):
        result = calculate(self.records(),issuer,start,end,as_of,mode,source_kind)
        key = fingerprint(result)
        with closing(self.store.connect()) as db, db:
            db.execute('INSERT OR IGNORE INTO accounting_calculations VALUES(?,?,?)',(key,now(),canonical(result)))
        return {'calculation_id':key,**result}

    def history(self):
        return {'facts':self.records(),'warning':'Revisions are candidates, not established restatements; no existing record is overwritten'}

    def calculation(self, key):
        with closing(self.store.connect()) as db:
            row = db.execute('SELECT data FROM accounting_calculations WHERE id=?',(key,)).fetchone()
        if not row:
            raise CreditError('unknown_calculation','No such accounting calculation')
        result = json.loads(row[0])
        if fingerprint(result) != key:
            raise CreditError('corrupt_calculation','Accounting calculation hash mismatch')
        return {'calculation_id':key,**result}
