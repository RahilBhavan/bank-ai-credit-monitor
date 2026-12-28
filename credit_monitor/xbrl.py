"""Read-only, accession-scoped audit of the workbench's reported inputs."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path

from .acquisition import fetch_companyfacts
from .evidence import MAX_DOCUMENT, read_json
from .financial import CIK, END, START, TAGS, decimal_value
from .metrics_adapter import PIN
from .published import ROLES

ROOT = Path(__file__).resolve().parents[1] / 'fixtures/source-backed'
EXTRACT = ROOT / 'apple-fy2025-companyfacts.json'
TELUS = '0001825155'
UNTAGGED_ACCESSION = '0001628280-24-021939'
APPLE_ACCESSION = '0000320193-25-000079'


def reported_inputs():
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
    for field, tag in TAGS.items():
        rows.append(dict(issuer=CIK, field=field, tag=tag, reported=amounts[field],
                         accession=APPLE_ACCESSION, filed='2025-10-31', start=START,
                         end=END, unit='USD', source='https://www.sec.gov/Archives/edgar/'
                         'data/320193/000032019325000079/aapl-20250927.htm'))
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
            rows.append(dict(item, status='no tag', reason='SEC filing index lists no XBRL files'))
            continue
        matches = [f for f in facts if all(f[k] == item[k] for k in keys)]
        values = sorted({f['value'] for f in matches})
        ok = values == [decimal_value(item['reported'])]
        rows.append(dict(item, status='matched' if ok else 'review', values=values,
                         pointers=[f['pointer'] for f in matches],
                         reason='exact' if ok else 'missing context' if not values
                         else 'conflicting facts' if len(values) > 1 else 'amount differs'))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument('--companyfacts', type=Path, help='Apple SEC JSON snapshot')
    source.add_argument('--fetch', type=Path, help='Save Apple SEC JSON to a new file')
    args = parser.parse_args()
    if args.fetch:
        fetch_companyfacts(CIK, args.fetch, os.environ.get('SEC_USER_AGENT'))
    path = args.fetch or args.companyfacts
    snapshot = extract(path) if path else load_extract()
    rows = check(reported_inputs(), snapshot['facts'])
    print(json.dumps({'apple_companyfacts_sha256': snapshot['sha256'], 'rows': rows}, indent=2))
    return int(any(row['status'] == 'review' for row in rows))


if __name__ == '__main__':
    raise SystemExit(main())
