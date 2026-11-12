"""Atomic local bundles with offline evidence, parser and deterministic replay checks."""
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import tempfile
from .evidence import CreditError, canonical, fingerprint, local_file, normalize, read_json
from .research import build_review


def markdown(review):
    # Source text remains quoted JSON in review.json, never executable HTML.
    lines = ['# Draft credit investigation memo', '', f'Issuer CIK: {review["issuer_id"]}',
             f'Cutoff: {review["cutoff"]}', f'Mode: {review["mode"]}',
             'Human validation: pending. No covenant-compliance determination.', '', '## Proposed source readings', '']
    for change in review['changes']:
        lines.append(f'- Disclosed aggregate revolver commitments: {change["old_value"]} → {change["new_value"]} USD; delta {change["delta"]} USD. This is not available liquidity.')
        lines.append('  Evidence span IDs: ' + ', '.join(change['formula_inputs']))
    if not review['changes']:
        lines.append('No unambiguous eligible commitment comparison is available.')
    lines += ['', '## Covenant request', '', 'uncomputed: ' + ', '.join(review['covenant']['missing']),
              '', '## Investigation queue', '']
    lines.extend('- ' + item['reason'] for item in review['investigation_queue'])
    lines += ['', '## Sources', '']
    for doc in review['documents']:
        # URLs are validated SEC originals; arbitrary filing text is never interpolated into Markdown.
        lines.append(f'- {doc["accession"]} / {doc["filename"]}: {doc["source_url"]} ({doc["representation"]}, {doc["ingest_status"]})')
    return '\n'.join(lines) + '\n'


def export_review(store, review_id, destination):
    review = store.review(review_id)
    destination = Path(destination).absolute()
    if destination.exists() or destination.is_symlink():
        raise CreditError('destination_exists', 'Exports are immutable; choose a new output directory')
    destination.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix='.' + destination.name + '.staging-', dir=destination.parent))
    try:
        (staging / 'blobs').mkdir()
        for doc in review['input_documents']:
            for key in ['sha256', 'text_sha256']:
                (staging / 'blobs' / doc[key]).write_bytes(store.blob(doc[key]))
        (staging / 'review.json').write_text(canonical(review) + '\n')
        (staging / 'memo.md').write_text(markdown(review))
        files = {str(p.relative_to(staging)): sha256(p.read_bytes()).hexdigest()
                 for p in sorted(staging.rglob('*')) if p.is_file()}
        manifest = {'schema_version': '0.1', 'review_id': review_id, 'files': files}
        # Manifest is last; unfinished staging directories never pass verification.
        (staging / 'manifest.json').write_text(canonical(manifest) + '\n')
        verify_bundle(staging)
        for path in staging.rglob('*'):
            if path.is_file():
                with path.open('rb') as handle:
                    os.fsync(handle.fileno())
        os.rename(staging, destination)
    except BaseException:
        # Remove only this function's unpublished staging directory, never a prior export.
        shutil.rmtree(staging)
        raise
    return {'status': 'exported', 'path': str(destination), 'review_id': review_id,
            'manifest_sha256': sha256((destination / 'manifest.json').read_bytes()).hexdigest()}


def verify_bundle(directory):
    directory = Path(directory).resolve()
    manifest = read_json(directory / 'manifest.json')
    if set(manifest) != {'schema_version', 'review_id', 'files'} or manifest['schema_version'] != '0.1':
        raise CreditError('invalid_bundle', 'Invalid bundle manifest')
    if not isinstance(manifest['files'], dict) or not 2 <= len(manifest['files']) <= 202:
        raise CreditError('invalid_bundle', 'Invalid bundle file inventory')
    expected = set(manifest['files']) | {'manifest.json'}
    actual = set()
    for path in directory.rglob('*'):
        if path.is_symlink():
            raise CreditError('unsafe_bundle', 'Bundle must contain no symlinks')
        if path.is_file():
            actual.add(str(path.relative_to(directory)))
    if expected != actual:
        raise CreditError('incomplete_bundle', 'Bundle files do not match manifest inventory')
    for name, wanted in manifest['files'].items():
        path = local_file(directory, name)
        if not path.is_file() or path.stat().st_size > 32 * 1024 * 1024 or not isinstance(wanted, str) or sha256(path.read_bytes()).hexdigest() != wanted:
            raise CreditError('bundle_hash_mismatch', 'Bundle file checksum mismatch')
    review = read_json(directory / 'review.json', limit=32 * 1024 * 1024)
    if review['review_id'] != manifest['review_id'] or fingerprint({k: v for k, v in review.items() if k != 'review_id'}) != review['review_id']:
        raise CreditError('review_hash_mismatch', 'Review record changed')
    texts = {}
    for doc in review['input_documents']:
        raw_path = local_file(directory, 'blobs/' + doc['sha256'])
        text_path = local_file(directory, 'blobs/' + doc['text_sha256'])
        if sha256(raw_path.read_bytes()).hexdigest() != doc['sha256'] or sha256(text_path.read_bytes()).hexdigest() != doc['text_sha256']:
            raise CreditError('source_hash_mismatch', 'Source content address mismatch')
        text, problems = normalize(raw_path.read_bytes(), doc['representation'])
        if problems != doc['parse_issues'] or text != text_path.read_text():
            raise CreditError('parser_replay_mismatch', 'Archived parser replay differs')
        texts[doc['document_id']] = text
    # Archive rejected/quarantined inputs as well, so all eligibility decisions replay.
    class Offline:
        def documents(self, cik):
            return review['input_documents']
        def text(self, doc):
            return texts[doc['document_id']]
        def save_review(self, value):
            return value
    rebuilt = build_review(Offline(), review['issuer_id'], review['cutoff'], review['mode'])
    for key in rebuilt:
        if rebuilt[key] != review[key]:
            raise CreditError('calculation_replay_mismatch', 'Stored evidence/calculation does not replay: ' + key)
    if (directory / 'memo.md').read_text() != markdown(review):
        raise CreditError('memo_replay_mismatch', 'Memo differs from deterministic review')
    return {'status': 'verified', 'review_id': review['review_id'], 'files_verified': len(manifest['files']),
            'calculation_replay': 'passed', 'human_validation': 'pending', 'network_calls': 0}
