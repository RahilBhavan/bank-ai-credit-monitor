#!/usr/bin/env python3
"""Exercise the S1 CLI on a supplied actual manifest; preserve every command/output."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    transcript = []
    def cli(*arguments, expected=0):
        command = [sys.executable, '-B', '-m', 'credit_monitor', '--store', str(args.out/'store'), *arguments]
        result = subprocess.run(command, cwd=ROOT, text=True, capture_output=True)
        transcript.append({'command': command, 'exit_code': result.returncode,
                           'expected_exit_code': expected, 'stdout': result.stdout, 'stderr': result.stderr})
        (args.out/'commands.json').write_text(json.dumps(transcript, indent=2)+'\n')
        if result.returncode != expected:
            raise AssertionError(result.stdout+result.stderr)
        return json.loads(result.stdout)
    first = cli('import', '--manifest', str(args.manifest.resolve()))
    assert first['created'] == 4, first
    again = cli('import', '--manifest', str(args.manifest.resolve()))
    assert again['created'] == 0 and again['reused'] == 4, again
    review_args = ('review', '--issuer', '0000923796', '--as-of', '2025-07-17T23:59:59-04:00', '--mode', 'source_available')
    after = cli(*review_args)
    assert after['changes'][0]['delta'] == '140000000', after
    assert after['changes'][0]['percent_change'] == '45.16'
    assert after['covenant']['status'] == 'uncomputed' and after['covenant']['value'] is None
    assert all(d['ingest_status'] == 'partial' for d in after['documents'])
    repeat = cli(*review_args)
    assert repeat['review_id'] == after['review_id']
    before = cli('review', '--issuer', '0000923796', '--as-of', '2025-07-16T23:59:59-04:00', '--mode', 'source_available')
    assert not before['changes']
    actual = cli('review', '--issuer', '0000923796', '--as-of', '2025-07-17T23:59:59-04:00', '--mode', 'system_known')
    assert not actual['documents'] and not actual['changes']
    cli('export', '--review', after['review_id'], '--out', str(args.out/'bundle'))
    proof = cli('verify', str(args.out/'bundle'))
    assert proof['status'] == 'verified' and proof['network_calls'] == 0
    cli('export', '--review', before['review_id'], '--out', str(args.out/'before-bundle'))
    assert cli('verify', str(args.out/'before-bundle'))['status'] == 'verified'
    shutil.copytree(args.out/'bundle', args.out/'tampered-bundle')
    (args.out/'tampered-bundle/memo.md').write_text('altered')
    bad = cli('verify', str(args.out/'tampered-bundle'), expected=2)
    assert bad['code'] == 'bundle_hash_mismatch'
    reconciliation = cli('reconcile')
    assert reconciliation['orphan_or_staging_files'] == []
    summary = {'status': 'passed', 'observed_at': datetime.now(timezone.utc).isoformat(),
               'commands': len(transcript), 'review_id': after['review_id'], 'commitment_delta_usd': '140000000',
               'percent_change': '45.16', 'covenant': after['covenant'], 'source_representation': 'web_text_excerpt',
               'source_coverage': 'partial', 'original_http_archive': 'not_captured',
               'scripted_sec_fetch': 'not_run_contact_not_configured',
               'cutoff_exclusion': 'passed', 'historical_system_known_refusal': 'passed',
               'duplicate_restart': 'passed', 'offline_replay': proof, 'tamper_detection': bad,
               'human_validation': 'pending', 'app_scope': 'S1 only, not complete workbench'}
    (args.out/'summary.json').write_text(json.dumps(summary, indent=2)+'\n')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
