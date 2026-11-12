"""Closed term proposal schema, definition closure and exact typed arithmetic.

All values are proposals until an external operator records an approval of the
exact source/definition snapshot. This module supplies no legal interpretations.
"""
from datetime import date
from decimal import Decimal, localcontext
from fractions import Fraction
import re
from .evidence import CreditError, fingerprint

TERM_ENGINE = 'credit-contract-0.1'
OPS = {'sum', 'subtract', 'divide', 'min', 'max'}
UNITS = {'USD', 'ratio'}


def decimal(value):
    if not isinstance(value, str) or len(value) > 64 or not re.fullmatch(r'-?\d{1,30}(?:\.\d{1,20})?', value):
        raise ValueError('Expected bounded decimal string without exponent')
    return Fraction(Decimal(value))


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9:_-]{1,100}', value):
        raise ValueError('Invalid semantic ID')


def interval(value, nullable=False):
    if value is None and nullable:
        return
    if not isinstance(value, dict) or set(value) != {'start', 'end'}:
        raise ValueError('Expected a closed start/end interval')
    if date.fromisoformat(value['start']) > date.fromisoformat(value['end']):
        raise ValueError('Reversed interval')


def spans(value):
    if not isinstance(value, list) or len(value) > 20:
        raise ValueError('Expected at most 20 source spans')
    for span in value:
        if set(span) != {'document_id', 'text_sha256', 'start_char', 'end_char', 'quote'}:
            raise ValueError('Invalid source span fields')
        for field in ['document_id', 'text_sha256']:
            if not re.fullmatch('[a-f0-9]{64}', span[field]):
                raise ValueError('Invalid source content ID')
        if type(span['start_char']) is not int or type(span['end_char']) is not int or not 0 <= span['start_char'] < span['end_char']:
            raise ValueError('Invalid source span offsets')
        if not isinstance(span['quote'], str) or not 0 < len(span['quote']) <= 20000:
            raise ValueError('Invalid source quote')


def unresolved(value):
    if not isinstance(value, list) or len(value) > 100 or any(not isinstance(v, str) or not 1 <= len(v) <= 300 for v in value):
        raise ValueError('Invalid unresolved-field list')


def ast_refs(node, depth=0, budget=None):
    budget = [0] if budget is None else budget
    budget[0] += 1
    if depth > 12 or budget[0] > 200 or not isinstance(node, dict):
        raise ValueError('Formula exceeds bounded AST shape')
    if set(node) == {'ref'}:
        identifier(node['ref'])
        return {node['ref']}
    if set(node) == {'const', 'unit'}:
        decimal(node['const'])
        if node['unit'] not in UNITS:
            raise ValueError('Unsupported constant unit')
        return set()
    if set(node) != {'op', 'args'} or not isinstance(node['op'], str) or len(node['op']) > 30:
        raise ValueError('Invalid formula operation')
    if not isinstance(node['args'], list) or not 2 <= len(node['args']) <= 20:
        raise ValueError('Expected bounded formula arguments')
    if node['op'] in {'subtract', 'divide'} and len(node['args']) != 2:
        raise ValueError('Binary formula requires two arguments')
    return set().union(*(ast_refs(n, depth+1, budget) for n in node['args']))


def validate_proposal(value):
    required = {'schema_version', 'issuer_id', 'family_id', 'facility_id', 'source_kind', 'source_document_ids',
                'root_term', 'effective_from', 'effective_to', 'testing_dates', 'measurement_period',
                'terms', 'thresholds', 'exceptions', 'unresolved', 'borrower_names', 'consolidation_scope'}
    term_keys = {'term_id', 'name', 'kind', 'unit', 'value', 'period', 'formula', 'definition_refs',
                 'evidence', 'unresolved', 'cap', 'eligibility_period'}
    try:
        if not isinstance(value, dict) or set(value) != required or value['schema_version'] != '0.1':
            raise ValueError('Unknown term proposal fields/version')
        if not re.fullmatch(r'\d{10}', value['issuer_id']):
            raise ValueError('Expected canonical issuer CIK')
        for field in ['family_id', 'facility_id', 'root_term']:
            identifier(value[field])
        if not isinstance(value['borrower_names'], list) or not 1 <= len(value['borrower_names']) <= 20 or any(not isinstance(n,str) or not 1 <= len(n.strip()) <= 300 for n in value['borrower_names']):
            raise ValueError('Explicit borrower legal names are required; issuer is not a substitute')
        if not isinstance(value['consolidation_scope'],str) or not 1 <= len(value['consolidation_scope'].strip()) <= 300:
            raise ValueError('Explicit financial consolidation scope required')
        if value['source_kind'] not in {'real_source', 'synthetic'}:
            raise ValueError('Invalid source kind')
        ids = value['source_document_ids']
        if not isinstance(ids, list) or not 1 <= len(ids) <= 100 or len(set(ids)) != len(ids) or any(not re.fullmatch('[a-f0-9]{64}', x) for x in ids):
            raise ValueError('Expected unique source document IDs')
        for field in ['effective_from', 'effective_to']:
            if value[field] is not None:
                date.fromisoformat(value[field])
        if value['effective_from'] and value['effective_to'] and value['effective_from'] > value['effective_to']:
            raise ValueError('Reversed effective interval')
        if not isinstance(value['testing_dates'], list) or not 1 <= len(value['testing_dates']) <= 100:
            raise ValueError('Expected explicitly reviewed testing dates')
        for d in value['testing_dates']:
            date.fromisoformat(d)
        if len(set(value['testing_dates'])) != len(value['testing_dates']):
            raise ValueError('Duplicate testing date')
        interval(value['measurement_period'])
        unresolved(value['unresolved'])
        if not isinstance(value['terms'], list) or not 1 <= len(value['terms']) <= 100:
            raise ValueError('Expected bounded term set')
        seen = set()
        for term in value['terms']:
            if set(term) != term_keys:
                raise ValueError('Unknown or missing term fields')
            identifier(term['term_id'])
            if term['term_id'] in seen:
                raise ValueError('Duplicate term ID')
            seen.add(term['term_id'])
            if not isinstance(term['name'], str) or not 1 <= len(term['name']) <= 300 or term['unit'] not in UNITS:
                raise ValueError('Invalid term name/unit')
            if term['kind'] not in {'input', 'definition', 'addback'}:
                raise ValueError('Unsupported term kind')
            spans(term['evidence'])
            unresolved(term['unresolved'])
            if not isinstance(term['definition_refs'], list) or len(set(term['definition_refs'])) != len(term['definition_refs']):
                raise ValueError('Invalid definition references')
            for reference in term['definition_refs']:
                identifier(reference)
            if term['kind'] == 'definition':
                if term['value'] is not None or term['period'] is not None or term['cap'] is not None or term['eligibility_period'] is not None:
                    raise ValueError('Definition must use formula rather than an input value')
                if term['formula'] is not None and ast_refs(term['formula']) != set(term['definition_refs']):
                    raise ValueError('Declared references must match formula references')
            else:
                if term['formula'] is not None or term['definition_refs']:
                    raise ValueError('Input/addback cannot contain a hidden formula')
                if term['value'] is not None:
                    number = decimal(term['value'])
                    if term['kind'] == 'addback' and number < 0:
                        raise ValueError('Addback must be nonnegative')
                if term['period'] is not None:
                    period = term['period']
                    if set(period) != {'kind', 'start', 'end'} or period['kind'] not in {'instant', 'four_quarters'}:
                        raise ValueError('Invalid financial period')
                    date.fromisoformat(period['end'])
                    if period['kind'] == 'instant':
                        if period['start'] is not None:
                            raise ValueError('Instant fact cannot have duration start')
                    else:
                        interval({'start': period['start'], 'end': period['end']})
                if term['kind'] == 'addback':
                    if term['cap'] is not None and decimal(term['cap']) < 0:
                        raise ValueError('Negative addback cap')
                    if term['unit'] != 'USD':
                        raise ValueError('Only USD addbacks implemented')
                    interval(term['eligibility_period'], nullable=True)
                elif term['cap'] is not None or term['eligibility_period'] is not None:
                    raise ValueError('Ordinary input cannot hide addback adjustments')
        root = next((t for t in value['terms'] if t['term_id'] == value['root_term']), None)
        if root and (root['kind'] != 'definition' or root['unit'] != 'ratio'):
            raise ValueError('Root must be an explicit ratio definition, not a supplied numeric result')
        if not isinstance(value['thresholds'], list) or len(value['thresholds']) > 100:
            raise ValueError('Invalid threshold schedule')
        for threshold in value['thresholds']:
            if set(threshold) != {'start', 'end', 'comparator', 'value', 'evidence'}:
                raise ValueError('Invalid threshold fields')
            date.fromisoformat(threshold['start'])
            if threshold['end'] is not None and date.fromisoformat(threshold['start']) > date.fromisoformat(threshold['end']):
                raise ValueError('Reversed threshold interval')
            if threshold['comparator'] not in {'<=', '>='}:
                raise ValueError('Unsupported comparator')
            decimal(threshold['value'])
            spans(threshold['evidence'])
        if not isinstance(value['exceptions'], list) or len(value['exceptions']) > 100:
            raise ValueError('Invalid exceptions')
        for exception in value['exceptions']:
            if set(exception) != {'exception_id', 'disposition', 'evidence'}:
                raise ValueError('Invalid exception fields')
            identifier(exception['exception_id'])
            if exception['disposition'] not in {'resolved_no_effect', 'unresolved'}:
                raise ValueError('Effects needing special interpretation must remain unresolved')
            spans(exception['evidence'])
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        raise CreditError('invalid_term_proposal', str(exc))
    return value


def definition_issues(proposal):
    terms = {t['term_id']: t for t in proposal['terms']}
    issues = ['unresolved:' + r for r in proposal['unresolved']]
    visited, active = set(), set()
    def walk(identifier):
        if identifier in active:
            issues.append('cyclic_definition:' + identifier)
            return
        if identifier in visited:
            return
        if identifier not in terms:
            issues.append('missing_definition:' + identifier)
            return
        active.add(identifier)
        term = terms[identifier]
        if not term['evidence']:
            issues.append('missing_evidence:' + identifier)
        issues.extend('unresolved:' + identifier + ':' + r for r in term['unresolved'])
        if term['kind'] == 'definition':
            if term['formula'] is None:
                issues.append('missing_formula:' + identifier)
            else:
                def scan(node):
                    if 'op' in node:
                        if node['op'] not in OPS:
                            issues.append('unsupported_operator:' + node['op'])
                        for arg in node['args']:
                            scan(arg)
                scan(term['formula'])
            for ref in term['definition_refs']:
                walk(ref)
        else:
            if term['value'] is None:
                issues.append('missing_input:' + identifier)
            if term['period'] is None:
                issues.append('missing_period:' + identifier)
            if term['kind'] == 'addback':
                if term['cap'] is None:
                    issues.append('missing_addback_cap:' + identifier)
                if term['eligibility_period'] is None:
                    issues.append('missing_addback_eligibility:' + identifier)
        active.remove(identifier)
        visited.add(identifier)
    walk(proposal['root_term'])
    if proposal['effective_from'] is None:
        issues.append('unknown_effective_date')
    if not proposal['thresholds']:
        issues.append('missing_threshold')
    ordered = sorted(proposal['thresholds'], key=lambda t:t['start'])
    for i, threshold in enumerate(ordered):
        if not threshold['evidence']:
            issues.append('missing_threshold_evidence')
        if i and (ordered[i-1]['end'] is None or threshold['start'] <= ordered[i-1]['end']):
            issues.append('overlapping_thresholds')
    for day in proposal['testing_dates']:
        if len([t for t in ordered if t['start']<=day and (t['end'] is None or day<=t['end'])]) != 1:
            issues.append('threshold_gap_or_overlap_at_testing_date:'+day)
    for exception in proposal['exceptions']:
        if exception['disposition'] == 'unresolved' or not exception['evidence']:
            issues.append('unresolved_exception:' + exception['exception_id'])
    # Count addback occurrences through the expanded dependency DAG, saturating
    # counts at two. Repeated memoized values must not hide double counting.
    counts_cache = {}
    def counts(term_id, trail):
        if term_id in trail or term_id not in terms:
            return {}
        if term_id in counts_cache:
            return counts_cache[term_id]
        item = terms[term_id]
        if item['kind'] == 'addback':
            result = {term_id:1}
        elif item['kind'] != 'definition' or item['formula'] is None:
            result = {}
        else:
            def count_node(node):
                if 'ref' in node:
                    return counts(node['ref'],trail | {term_id})
                total = {}
                for child in node.get('args',[]):
                    for key,value in count_node(child).items():
                        total[key]=min(2,total.get(key,0)+value)
                return total
            result=count_node(item['formula'])
        counts_cache[term_id]=result
        return result
    for term_id,count in counts(proposal['root_term'],set()).items():
        if count>1:
            issues.append('repeated_addback_dependency:'+term_id)
    return sorted(set(issues))


def exact(value):
    with localcontext() as ctx:
        ctx.prec = max(50, len(str(value.numerator))+len(str(value.denominator))+5)
        display = format(Decimal(value.numerator)/Decimal(value.denominator), 'f')
        rounded = str((Decimal(value.numerator)/Decimal(value.denominator)).quantize(Decimal('.01')))
    return {'numerator': str(value.numerator), 'denominator': str(value.denominator),
            'decimal': display, 'display_2dp': rounded}


def uncomputed(reasons, **context):
    return {'status': 'uncomputed', 'value': None, 'missing': sorted(set(reasons)),
            'engine_version': TERM_ENGINE, 'notice': 'No legal compliance opinion', **context}


def evaluate(proposal, testing_date):
    """Pure exact interpreter; called only after source/approval/cutoff checks."""
    day = date.fromisoformat(testing_date).isoformat()
    issues = definition_issues(proposal)
    if day not in proposal['testing_dates']:
        issues.append('not_an_approved_testing_date')
    if proposal['effective_from'] is None or day < proposal['effective_from'] or (proposal['effective_to'] and day > proposal['effective_to']):
        issues.append('outside_effective_interval')
    schedules = [t for t in proposal['thresholds'] if t['start'] <= day and (t['end'] is None or day <= t['end'])]
    if len(schedules) != 1:
        issues.append('threshold_gap_or_overlap')
    if proposal['measurement_period']['end'] != day:
        issues.append('measurement_period_mismatch')
    if issues:
        return uncomputed(issues)
    terms = {t['term_id']:t for t in proposal['terms']}
    memo, trace = {}, []
    def node(expr):
        if 'ref' in expr:
            return term(expr['ref'])
        if 'const' in expr:
            return decimal(expr['const']), expr['unit']
        children = [node(arg) for arg in expr['args']]
        values, units = [c[0] for c in children], [c[1] for c in children]
        op = expr['op']
        if op == 'divide':
            if values[1] <= 0:
                raise ValueError('nonpositive_denominator')
            if units == ['USD', 'USD'] or units == ['ratio', 'ratio']:
                unit = 'ratio'
            elif units == ['USD', 'ratio']:
                unit = 'USD'
            else:
                raise ValueError('unsupported_division_units')
            result = values[0]/values[1]
        else:
            if len(set(units)) != 1:
                raise ValueError('unit_mismatch')
            unit = units[0]
            result = {'sum': lambda:sum(values), 'subtract':lambda:values[0]-values[1],
                      'min':lambda:min(values),'max':lambda:max(values)}[op]()
        if result.numerator.bit_length() > 4096 or result.denominator.bit_length() > 4096:
            raise ValueError('arithmetic_resource_limit')
        return result, unit
    def term(identifier):
        if identifier in memo:
            return memo[identifier]
        item = terms[identifier]
        if item['kind'] == 'definition':
            value, unit = node(item['formula'])
            if unit != item['unit']:
                raise ValueError('declared_definition_unit_mismatch')
        else:
            period = item['period']
            if period['end'] != day:
                raise ValueError('input_period_end_mismatch:' + identifier)
            if period['kind'] == 'four_quarters' and period['start'] != proposal['measurement_period']['start']:
                raise ValueError('input_period_start_mismatch:' + identifier)
            value, unit = decimal(item['value']), item['unit']
            if item['kind'] == 'addback':
                if period['kind'] != 'four_quarters' or item['eligibility_period']['start'] > proposal['measurement_period']['start'] or item['eligibility_period']['end'] < day:
                    raise ValueError('addback_outside_eligibility:' + identifier)
                value = min(value, decimal(item['cap']))
        memo[identifier] = value, unit
        trace.append({'term_id':identifier,'value':exact(value),'unit':unit,'evidence':item['evidence'],
                      'formula':item['formula'],'cap':item['cap']})
        return value, unit
    try:
        value, unit = term(proposal['root_term'])
        if unit != 'ratio':
            raise ValueError('root_must_be_ratio')
        threshold = schedules[0]
        limit = decimal(threshold['value'])
        less = threshold['comparator'] == '<='
        headroom = limit-value if less else value-limit
        return {'status':'computed','value':exact(value),'unit':'ratio','formula_trace':trace,
                'comparison':{'comparator':threshold['comparator'],'threshold':exact(limit),
                              'arithmetic_satisfied':value <= limit if less else value >= limit,
                              'headroom_ratio':exact(headroom)},
                'source_kind':proposal['source_kind'],'testing_date':day,'engine_version':TERM_ENGINE,
                'notice':'Arithmetic over operator-reviewed definitions; not a legal compliance opinion'}
    except (ValueError, ZeroDivisionError) as exc:
        return uncomputed([str(exc)])
