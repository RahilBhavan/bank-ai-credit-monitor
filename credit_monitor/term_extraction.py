"""Conservative cited schedule candidates; extraction never approves a term."""
from contextlib import closing
from datetime import datetime
import re
from .evidence import CreditError, fingerprint

DATE = r'(?:\d{4}-\d{2}-\d{2}|[A-Z][a-z]+\s+\d{1,2},\s*\d{4})'
ROW = re.compile(r'(?P<start>'+DATE+r'|Effective Date)\s+through\s+(?P<end>'+DATE+r')\s*\|?\s*(?P<ratio>\d+(?:\.\d+)?)\s*:\s*1(?:\.00)?', re.I)
FOREVER = re.compile(r'(?P<start>'+DATE+r')\s+and thereafter\s*\|?\s*(?P<ratio>\d+(?:\.\d+)?)\s*:\s*1(?:\.00)?', re.I)


def date_text(value):
    for pattern in ['%Y-%m-%d','%B %d, %Y']:
        try:
            return datetime.strptime(value.strip(),pattern).date().isoformat()
        except ValueError:
            pass
    return None


def extract_candidates(store, document_id):
    with closing(store.connect()) as db:
        row=db.execute('SELECT data FROM documents WHERE id=?',(document_id,)).fetchone()
    if not row:
        raise CreditError('document_not_found','No local source document')
    import json
    doc=json.loads(row[0]);text=store.text(doc)
    return schedule_candidates(doc, text)


def schedule_candidates(doc, text):
    """Run the existing schedule rules on one identified source representation."""
    document_id = doc['document_id']
    unresolved=['approved_definition_closure','contractual_input_mapping','exceptions_and_applicability_review']
    candidates=[]
    # Scope to the named covenant section; do not mix restricted-payment ratios or first-lien tests.
    heading=re.search(r'(?:Section\s+6\.09\s+)?Certain Financial Covenants',text,re.I)
    total=re.search(r'\(a\)\s+Total Leverage Ratio',text[heading.end():],re.I) if heading else None
    total_end=heading.end()+total.end() if total else None
    following=re.search(r'\(b\)\s+First Lien Leverage Ratio',text[total_end:],re.I) if total else None
    if doc['ingest_status']=='quarantined':
        unresolved.append('quarantined_source')
    elif not heading or not total or not following:
        unresolved.append('complete_total_leverage_section_not_located')
    else:
        start=total_end;end=start+following.start();section=text[start:end]
        if not re.search(r'last day of each.*fiscal quarters',section,re.I):
            unresolved.append('testing_rule_not_located')
        if not re.search(r'not permit.*to exceed',section,re.I):
            unresolved.append('maximum_comparator_not_located')
        for pattern in [ROW,FOREVER]:
            for match in pattern.finditer(section):
                lo=start+match.start();hi=start+match.end()
                effective=date_text(match['start'])
                candidate={'kind':'total_leverage_threshold','start':effective,
                           'end':date_text(match['end']) if 'end' in match.groupdict() else None,
                           'comparator':'<=','value':match['ratio'],'testing_rule':'fiscal_quarter_end',
                           'evidence':{'document_id':document_id,'text_sha256':doc['text_sha256'],
                                       'start_char':lo,'end_char':hi,'quote':text[lo:hi]},
                           'context_evidence':{'document_id':document_id,'text_sha256':doc['text_sha256'],
                                               'start_char':heading.start(),'end_char':end,
                                               'quote':text[heading.start():end]},
                           'approval_state':'proposed','unresolved':[]}
                if effective is None:
                    candidate['unresolved'].append('effective_date_reference_unresolved')
                candidates.append(candidate)
        if not candidates:
            unresolved.append('threshold_rows_not_located')
    if doc['coverage']!='complete_document':
        unresolved.append('source_coverage_incomplete')
    return {'schema_version':'0.1','document_id':document_id,'parser':'credit-schedule-candidates-0.1',
            'candidates':candidates,'status':'needs_review','unresolved':sorted(set(unresolved)),
            'proposal_hash':fingerprint(candidates),'source_kind':doc['source_kind'],
            'notice':'Bounded section/row heuristics; not semantic support, operative contract or approved terms'}
