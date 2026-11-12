"""Pinned snapshot adapter; never imports or executes sibling repository code.
Selection policy adapted from financial-metrics-analyst (MIT, Rahil Bhavan 2026).
License and exact static source pins are in docs/implementation/.
"""
from hashlib import sha256
from pathlib import Path
from .evidence import CreditError, read_json
from .financial import CIK, END, START, TAGS

PIN = Path(__file__).resolve().parent.parent / 'docs/implementation/metrics-pin.json'


def load_pinned(root):
    root = Path(root).resolve()
    pin = read_json(PIN)
    bodies = {}
    for name, expected in pin['files'].items():
        raw = (root/name).read_bytes()
        if sha256(raw).hexdigest() != expected:
            raise CreditError('adapter_pin_mismatch','Reviewed snapshot or compatibility source changed: '+name)
        bodies[name] = raw
    facts = read_json(root/'data/companyfacts.json',8*1024*1024)
    submissions = read_json(root/'data/submissions.json')
    manifest = read_json(root/'data/manifest.json')
    if str(facts['cik']).zfill(10) != CIK or str(submissions['cik']).zfill(10) != CIK:
        raise CreditError('wrong_entity','Pinned snapshot has wrong issuer')
    recent = submissions['filings']['recent']
    filings = {a:{k:recent[k][i] for k in ['filingDate','reportDate','form','primaryDocument']} for i,a in enumerate(recent['accessionNumber'])}
    rows = []
    for metric,tag in TAGS.items():
        for unit, raw_rows in facts['facts']['us-gaap'][tag]['units'].items():
            for i,raw in enumerate(raw_rows):
                if raw.get('end') != END:
                    continue
                filing = filings.get(raw.get('accn'))
                valid = bool(filing and filing['filingDate']==raw.get('filed') and filing['form']==raw.get('form')
                             and raw.get('form') in {'10-K','10-K/A'} and raw.get('fp')=='FY'
                             and filing['reportDate'] >= END and type(raw.get('fy')) is int)
                filename = filing['primaryDocument'] if filing else 'unindexed'
                rows.append({'issuer_id':CIK,'metric':metric,'unit':unit,'start':raw.get('start'),
                             'end':raw['end'],'context':'consolidated_entity','value':str(raw['val']),
                             'sign_rule':'positive_payment' if metric=='capital_expenditures' else 'signed_cash_flow',
                             'filed_date':raw['filed'],'accession':raw['accn'],
                             'source_url':f"https://www.sec.gov/Archives/edgar/data/{int(CIK)}/{raw['accn'].replace('-','')}/{filename}",
                             'source_sha256':pin['files']['data/companyfacts.json'],
                             'source_pointer':f'/facts/us-gaap/{tag}/units/{unit}/{i}',
                             'validity':'ok' if valid else 'invalid_metadata'})
    batch = {'schema_version':'0.1','source_kind':'real_source','facts':rows,
             'adapter_commit':pin['commit'],'upstream_captured_at':manifest['captured_at'],
             'scope':pin['scope']}
    return batch,bodies
