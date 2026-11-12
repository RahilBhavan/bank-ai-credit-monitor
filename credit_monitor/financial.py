"""Exact accounting selection. No contractual definition or approval authority."""
from datetime import date
from decimal import Decimal
from fractions import Fraction
import re
from .evidence import CreditError, availability, timestamp

DEFINITION = 'analytical-fcf-cfo-minus-cash-ppe-v1'
START, END = '2024-09-29', '2025-09-27'
CIK = '0000320193'
TAGS = {'operating_cash_flow': 'NetCashProvidedByUsedInOperatingActivities',
        'capital_expenditures': 'PaymentsToAcquirePropertyPlantAndEquipment'}


def decimal_value(value):
    if not isinstance(value, str) or not re.fullmatch(r'-?\d{1,30}(\.\d{1,12})?', value):
        raise CreditError('invalid_fact', 'Fact value must be a bounded exact decimal string')
    return Fraction(Decimal(value))


def exact_text(value):
    from decimal import localcontext
    with localcontext() as ctx:
        ctx.prec = 64
        return format(Decimal(value.numerator)/Decimal(value.denominator),'f')


def normalized_amount(value, rule):
    value = decimal_value(value)
    if rule == 'signed_cash_flow':
        return value
    if rule == 'positive_payment' and value >= 0:
        return value
    if rule == 'statement_negative_outflow' and value <= 0:
        return -value
    raise CreditError('sign_mismatch', 'Amount contradicts its recorded sign convention')


def validate_batch(value):
    """Public normalized import boundary is synthetic only; real data uses pinned adapter."""
    required = {'issuer_id','metric','unit','start','end','context','value','sign_rule',
                'filed_date','accession','source_url','source_sha256','source_pointer','validity'}
    try:
        if set(value) != {'schema_version','source_kind','facts'} or value['schema_version'] != '0.1' or value['source_kind'] != 'synthetic':
            raise ValueError('Only explicitly synthetic normalized batches are accepted')
        if not 1 <= len(value['facts']) <= 1000:
            raise ValueError('Expected 1-1000 facts')
        for f in value['facts']:
            if set(f) != required or not re.fullmatch(r'\d{10}', f['issuer_id']) or f['metric'] not in TAGS:
                raise ValueError('Invalid fact identity/fields')
            decimal_value(f['value'])
            for k in ['start','end','filed_date']:
                date.fromisoformat(f[k])
            if f['start'] > f['end'] or f['filed_date'] < f['end']:
                raise ValueError('Invalid period/filing chronology')
            if f['sign_rule'] not in {'signed_cash_flow','positive_payment','statement_negative_outflow'}:
                raise ValueError('Unknown sign rule')
            if not re.fullmatch(r'\d{10}-\d{2}-\d{6}', f['accession']) or not re.fullmatch(r'[a-f0-9]{64}',f['source_sha256']):
                raise ValueError('Invalid source identity')
            if f['validity'] not in {'ok','invalid_metadata'} or any(not isinstance(f[k],str) or not 1 <= len(f[k]) <= 1000 for k in ['unit','context','source_url','source_pointer']):
                raise ValueError('Invalid context/source')
    except (KeyError, TypeError, ValueError) as exc:
        raise CreditError('invalid_facts', str(exc))
    return value


def select(records, issuer, metric, start, end, cutoff, mode, source_kind):
    eligible, rejected = [], []
    for f in records:
        reason = None
        # Wrong issuers and origins cannot contaminate or satisfy this review.
        if f['issuer_id'] != issuer or f['source_kind'] != source_kind or f['metric'] != metric:
            continue
        if f['end'] != end:
            continue
        if availability(f) > cutoff:
            reason = 'filed_after_cutoff'
        elif mode == 'system_known' and timestamp(f['ingested_at']) > cutoff:
            reason = 'not_system_known'
        elif f['start'] != start:
            reason = 'period_mismatch'
        elif f['unit'] != 'USD':
            reason = 'unit_mismatch'
        elif f['context'] != 'consolidated_entity':
            reason = 'context_mismatch'
        elif f['validity'] != 'ok':
            reason = f['validity']
        else:
            try:
                expected = 'signed_cash_flow' if metric == 'operating_cash_flow' else None
                if expected and f['sign_rule'] != expected:
                    raise CreditError('sign_mismatch','CFO requires signed cash flow')
                if not expected and f['sign_rule'] not in {'positive_payment','statement_negative_outflow'}:
                    raise CreditError('sign_mismatch','Capex requires explicit payment/outflow convention')
                normalized_amount(f['value'], f['sign_rule'])
            except CreditError:
                reason = 'sign_mismatch'
        if reason:
            rejected.append({'fact_id':f['fact_id'],'filed_date':f['filed_date'],'reason':reason})
        else:
            eligible.append(f)
    history = [{'fact_id':f['fact_id'],'filed_date':f['filed_date'],'value':f['value'],
                'revision_label':'reported_value_revision_candidate'} for f in sorted(eligible,key=lambda f:(f['filed_date'],f['fact_id']))]
    if not eligible:
        return {'status':'uncomputed','value':None,'reason':'no_comparable_fact','rejected':rejected,'history':history}
    latest = max(f['filed_date'] for f in eligible)
    dangerous = [r for r in rejected if r['filed_date'] >= latest and r['reason'] not in {'filed_after_cutoff','not_system_known'}]
    latest_rows = [f for f in eligible if f['filed_date'] == latest]
    values = {normalized_amount(f['value'],f['sign_rule']) for f in latest_rows}
    by_date = {}
    for f in eligible:
        by_date.setdefault(f['filed_date'],set()).add(normalized_amount(f['value'],f['sign_rule']))
    if dangerous or len(values) != 1 or any(len(v) > 1 for v in by_date.values()):
        return {'status':'uncomputed','value':None,'reason':'invalid_newer_or_ambiguous_fact','rejected':rejected,'history':history}
    selected = sorted(latest_rows,key=lambda f:f['fact_id'])[0]
    v = normalized_amount(selected['value'],selected['sign_rule'])
    return {'status':'selected','value':exact_text(v),
            'fact':selected,'equivalent_fact_ids':[f['fact_id'] for f in latest_rows], 'history':history,'rejected':rejected}


def calculate(records, issuer, start, end, as_of, mode, source_kind):
    cutoff = timestamp(as_of)
    if mode not in {'source_available','system_known'} or source_kind not in {'real_source','synthetic'}:
        raise CreditError('invalid_request','Explicit cutoff mode and source kind required')
    if issuer != CIK or (start,end) != (START,END):
        raise CreditError('outside_reviewed_scope','Adapter supports only Apple FY2025; no GEO proxy or contractual EBITDA')
    parts = {m:select(records,issuer,m,start,end,cutoff,mode,source_kind) for m in TAGS}
    base = {'definition_id':DEFINITION,'issuer_id':issuer,'start':start,'end':end,'unit':'USD',
            'mode':mode,'as_of':as_of,'source_kind':source_kind,'inputs':parts,
            'basis':'retrospective_source_available_reconstruction' if mode == 'source_available' else 'actual_local_system_knowledge',
            'coverage':'bounded_snapshot_not_complete_historical_universe','human_validation':'pending',
            'contractual_use':'requires_separate_approved_definition_and_input_mapping',
            'status':'uncomputed','value':None}
    capture_bounds = [timestamp(f['upstream_captured_at']) for f in records
                      if f['source_kind'] == 'real_source' and f['issuer_id'] == issuer and f.get('upstream_captured_at')]
    if source_kind == 'real_source' and capture_bounds and cutoff > max(capture_bounds):
        base['reasons'] = ['as_of_after_snapshot_coverage']
        return base
    if all(p['status'] == 'selected' for p in parts.values()):
        if len({p['fact']['accession'] for p in parts.values()}) != 1:
            base['reasons'] = ['mixed_filing_versions']
            return base
        # All values are finite decimal inputs; exact Fraction arithmetic avoids context rounding.
        v = decimal_value(parts['operating_cash_flow']['value']) - decimal_value(parts['capital_expenditures']['value'])
        # Difference of bounded decimals is representable exactly with 12 places.
        base.update(status='computed',value=exact_text(v))
    else:
        base['reasons'] = [m+':'+p['reason'] for m,p in parts.items() if p['status'] != 'selected']
    return base
