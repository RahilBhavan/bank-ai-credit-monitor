"""Deterministic, source-span-backed commitment comparison and conservative refusals."""
from decimal import Decimal, localcontext
import re
from .evidence import CreditError, eligible, fingerprint, timestamp

ENGINE_VERSION = 'credit-review-0.1'
COMMITMENT = re.compile(r'The aggregate amount of the Lenders[’\'] Revolving Credit Commitments[^\n]{0,250}', re.I)
MONEY = re.compile(r'\$\s*(?:\+\+)?([0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\+\+)?(?=[^0-9]|$)')


def observations(doc, text):
    result = []
    for match in COMMITMENT.finditer(text):
        quote = match.group(0)
        # Apply explicit web/HTML redline markers only for current-view amount selection.
        clean = re.sub(r'~~.*?~~', '', quote)
        amounts = MONEY.findall(clean)
        if len(amounts) != 1 or len(amounts[0].replace(',', '')) > 18:
            continue
        value = str(int(amounts[0].replace(',', '')))
        span = {'document_id': doc['document_id'], 'text_sha256': doc['text_sha256'],
                'start_char': match.start(), 'end_char': match.end(), 'quote': quote,
                'redline_role': 'mixed' if '~~' in quote or '++' in quote else 'current',
                'source_url': doc['source_url'], 'accession': doc['accession']}
        span['span_id'] = fingerprint(span)
        result.append({'field': 'aggregate_revolver_commitments', 'value': value, 'unit': 'USD',
                       'span': span, 'approval_state': 'proposed', 'semantic_support': 'not_independently_reviewed'})
    return result


def compare_commitments(old, new):
    before, after = Decimal(old['value']), Decimal(new['value'])
    delta = after-before
    with localcontext() as ctx:
        ctx.prec = 40
        percent = None if before == 0 else str((delta/before*100).quantize(Decimal('.01')))
    return {'kind': 'disclosed_commitment_change', 'old_value': str(before), 'new_value': str(after),
            'delta': str(delta), 'unit': 'USD', 'percent_change': percent,
            'formula': 'new_commitment - old_commitment',
            'formula_inputs': [old['span']['span_id'], new['span']['span_id']],
            'warning': 'Proposed source reading; not undrawn liquidity, contractual headroom or a compliance determination'}


def build_review(store, cik, cutoff, mode):
    cutoff_time = timestamp(cutoff)
    if mode not in {'source_available', 'system_known'}:
        raise CreditError('invalid_mode', 'Expected source_available or system_known')
    if not re.fullmatch(r'\d{10}', cik):
        raise CreditError('invalid_issuer', 'Use canonical 10-digit CIK')
    documents = store.documents(cik)
    selected, rejected, issues = [], [], []
    for doc in documents:
        ok, reason = eligible(doc, cutoff_time, mode)
        if not ok:
            rejected.append({'document_id': doc['document_id'], 'reason': reason})
            continue
        if doc['ingest_status'] == 'quarantined':
            issues.append({'reason': 'quarantined_document', 'document_id': doc['document_id']})
            continue
        selected.append(doc)
        if doc['coverage'] != 'complete_document':
            issues.append({'reason': 'excerpt_only_original_document_not_archived', 'document_id': doc['document_id']})
    candidates = []
    available_accessions = {d['accession'] for d in selected}
    for doc in selected:
        missing = sorted(set(doc['predecessors'])-available_accessions)
        if missing:
            issues.append({'reason': 'missing_predecessor', 'document_id': doc['document_id'], 'accessions': missing})
        for observation in observations(doc, store.text(doc)):
            candidates.append({'document_id': doc['document_id'], 'role': doc['role'],
                               'family_id': doc['family_id'], 'source_kind': doc['source_kind'], 'currency': doc['currency'], 'accession': doc['accession'], **observation})
    changes = []
    groups = sorted({c['family_id'] for c in candidates})
    for family in groups:
        old = [c for c in candidates if c['family_id'] == family and c['role'] == 'predecessor']
        new = [c for c in candidates if c['family_id'] == family and c['role'] == 'amendment']
        # More than one version is an investigation; never choose latest by accident.
        if len(old) == len(new) == 1:
            doc = next(d for d in selected if d['document_id'] == new[0]['document_id'])
            if old[0]['source_kind'] != new[0]['source_kind']:
                issues.append({'reason': 'mixed_synthetic_and_real_source_pair', 'family_id': family})
            elif old[0]['accession'] not in doc['predecessors']:
                issues.append({'reason': 'unlinked_predecessor', 'family_id': family})
            else:
                changes.append({'family_id': family, 'source_kind': doc['source_kind'], **compare_commitments(old[0], new[0])})
        else:
            issues.append({'reason': 'incomplete_or_ambiguous_commitment_pair', 'family_id': family})
    if not selected:
        issues.append({'reason': 'no_eligible_evidence'})
    if not candidates and selected:
        issues.append({'reason': 'no_unambiguous_supported_commitment_span'})
    missing = ['approved_definition_closure', 'approved_contractual_inputs', 'approved_applicability']
    covenant = {'status': 'uncomputed', 'value': None, 'missing': missing,
                'warning': 'No contractual calculation or compliance opinion is available in S1'}
    review = {'schema_version': '0.1', 'engine_version': ENGINE_VERSION, 'issuer_id': cik,
              'cutoff': cutoff_time.isoformat(), 'mode': mode, 'revision': 1, 'review_state': 'draft',
              'evidence_manifest_hash': fingerprint(selected), 'documents': selected, 'input_documents': documents,
              'rejected_documents': rejected, 'observations': candidates, 'changes': changes,
              'covenant': covenant, 'investigation_queue': issues + [{'reason': m} for m in missing],
              'human_validation': 'pending',
              'notice': ('Synthetic evidence present; not a real borrower assessment' if any(d['source_kind'] == 'synthetic' for d in selected) else ('Public-source reconstruction only' if mode == 'source_available' else 'Captured evidence available to this system only'))}
    return store.save_review(review)
