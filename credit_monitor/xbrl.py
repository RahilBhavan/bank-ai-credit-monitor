"""Read-only, accession-scoped audit of the workbench's reported inputs."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path

from .acquisition import fetch_companyfacts
from .evidence import CreditError, MAX_DOCUMENT, read_json
from .financial import CIK, DEFINITION, END, START, TAGS, decimal_value
from .metrics_adapter import PIN
from .published import ROLES

ROOT = Path(__file__).resolve().parents[1] / 'fixtures/source-backed'
EXTRACT = ROOT / 'apple-fy2025-companyfacts.json'
TELUS = '0001825155'
UNTAGGED_ACCESSION = '0001628280-24-021939'
APPLE_ACCESSION = '0000320193-25-000079'


def reported_inputs(calculation=ROOT / 'apple-fy2025-inputs.json'):
    folder = ROOT / 'telus-2024q1'
    manifest = read_json(folder / 'manifest.json')
    for name in ('source-transcription.txt', 'index-transcription.txt'):
        if sha256((folder / name).read_bytes()).hexdigest() != manifest['files'][name]:
            raise ValueError('Changed TELUS transcription')
    oracle = folder / 'ratio-oracle.json'
    if (manifest['issuer_id'] != TELUS or manifest['accession'] != UNTAGGED_ACCESSION
            or sha256(oracle.read_bytes()).hexdigest() != manifest['files'][oracle.name]):
        raise ValueError('Unreviewed TELUS fixture')
    data = read_json(oracle)
    if (data['issuer_id'] != TELUS or data['unit'] != 'USD_millions'
            or sorted(p['period'] for p in data['periods']) != ['2023-12-31', '2024-03-31']):
        raise ValueError('Unexpected TELUS scope')
    base = dict(issuer=TELUS, accession=UNTAGGED_ACCESSION, source=manifest['index_url'],
                tag=None, unit=data['unit'], filed=manifest['filed_date'])
    rows = [dict(base, field='cash_offset_limit', reported=data['cash_offset_limit']['value'])]
    for period in data['periods']:
        if set(period['fields']) != ROLES:
            raise ValueError('Incomplete TELUS reconciliation')
        for field, item in period['fields'].items():
            rows.append({**base, 'field': field, 'end': period['period'],
                         'unit': 'ratio' if field == 'issuer_ratio' else data['unit'],
                         'reported': item['value']})

    # FY2025 10-K cash flows, USD millions converted to USD. Payments use
    # the positive magnitude convention of the US GAAP payments concept.
    amounts = {'operating_cash_flow': '111482000000', 'capital_expenditures': '12715000000'}
    calc = read_json(calculation)
    scope = dict(definition_id=DEFINITION, issuer_id=CIK, start=START, end=END,
                 unit='USD', source_kind='real_source', status='computed')
    if any(calc[k] != v for k, v in scope.items()) or set(calc['inputs']) != set(TAGS):
        raise ValueError('Expected a computed Apple FY2025 real-source FCF calculation')
    pinned = load_extract()
    for field, tag in TAGS.items():
        part = calc['inputs'][field]
        fact = part['fact']
        if part['status'] != 'selected':
            raise ValueError('Expected selected inputs')
        expected = dict(issuer_id=CIK, metric=field, source_kind='real_source',
                        context='consolidated_entity', accession=APPLE_ACCESSION,
                        filed_date='2025-10-31', start=START, end=END, unit='USD',
                        sign_rule='positive_payment' if field == 'capital_expenditures'
                        else 'signed_cash_flow', source_sha256=pinned['sha256'],
                        source_url='https://www.sec.gov/Archives/edgar/data/320193/'
                        '000032019325000079/aapl-20250927.htm',
                        source_pointer=next(f['pointer'] for f in pinned['facts'] if f['tag'] == tag))
        rows.append(dict(issuer=CIK, field=field, tag=tag, reported=part['value'],
                         recorded=fact['value'], statement=amounts[field],
                         context_errors=[k for k, v in expected.items() if fact[k] != v],
                         accession=fact['accession'], filed=fact['filed_date'], start=fact['start'],
                         end=fact['end'], unit=fact['unit'], source=fact['source_url']))
    return rows


def extract(path):
    data = read_json(path, MAX_DOCUMENT)
    if str(data['cik']).zfill(10) != CIK:
        raise ValueError('Wrong Companyfacts issuer')
    facts = []
    for tag in TAGS.values():
        units = data['facts']['us-gaap'].get(tag, {}).get('units', {})
        for i, row in enumerate(units.get('USD', [])):
            if row['accn'] != APPLE_ACCESSION or row['end'] != END:
                continue
            if row['form'] != '10-K' or row['fp'] != 'FY' or type(row['val']) is not int:
                raise ValueError('Unexpected annual fact metadata or amount')
            facts.append(dict(issuer=CIK, tag=tag, unit='USD', start=row['start'],
                              end=row['end'], filed=row['filed'], accession=row['accn'],
                              value=row['val'], pointer=f'/facts/us-gaap/{tag}/units/USD/{i}'))
    return {'sha256': sha256(path.read_bytes()).hexdigest(), 'facts': facts}


def load_extract():
    if sha256(EXTRACT.read_bytes()).hexdigest() != '696e7231281153303aaf08dd3fdaf615a87bfc584e63eccfcbf70f6438d9cfa1':
        raise ValueError('Changed Companyfacts extract')
    snapshot = read_json(EXTRACT)
    if snapshot['sha256'] != read_json(PIN)['files']['data/companyfacts.json']:
        raise ValueError('Unexpected snapshot provenance')
    return snapshot


def check(inputs, facts):
    rows = []
    keys = ('issuer', 'tag', 'unit', 'start', 'end', 'accession', 'filed')
    for item in inputs:
        if item['issuer'] == TELUS and item['accession'] == UNTAGGED_ACCESSION:
            unexpected = any(f['issuer'] == TELUS and f['accession'] == UNTAGGED_ACCESSION
                             for f in facts)
            rows.append(dict(item, status='review' if unexpected else 'no tag',
                             reason='unexpected accession facts' if unexpected else
                             'SEC filing index lists no XBRL files'))
            continue
        matches = [f for f in facts if all(f[k] == item[k] for k in keys)]
        values = sorted({f['value'] for f in matches})
        amounts = {decimal_value(item[k]) for k in ('reported', 'recorded', 'statement')}
        ok = not item['context_errors'] and len(values) == 1 and amounts == set(values)
        rows.append(dict(item, status='matched' if ok else 'review', values=values,
                         pointers=[f['pointer'] for f in matches],
                         reason='exact' if ok else 'calculation context differs'
                         if item['context_errors'] else 'missing context' if not values
                         else 'conflicting facts' if len(values) > 1 else 'amount differs'))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument('--companyfacts', type=Path, help='Apple SEC JSON snapshot')
    source.add_argument('--fetch', type=Path, help='Save Apple SEC JSON to a new file')
    parser.add_argument('--calculation', type=Path, default=ROOT / 'apple-fy2025-inputs.json',
                        help='JSON output of calculate-fcf for Apple FY2025')
    args = parser.parse_args()
    try:
        return audit(args)
    except (CreditError, OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError) as exc:
        parser.error(f'Cannot audit input: {exc}')


def audit(args):
    if args.fetch:
        fetch_companyfacts(CIK, args.fetch, os.environ.get('SEC_USER_AGENT'))
    path = args.fetch or args.companyfacts
    snapshot = extract(path) if path else load_extract()
    rows = check(reported_inputs(args.calculation), snapshot['facts'])
    print(json.dumps({'apple_companyfacts_sha256': snapshot['sha256'], 'rows': rows}, indent=2))
    return int(any(row['status'] == 'review' for row in rows))


if __name__ == '__main__':
    raise SystemExit(main())
