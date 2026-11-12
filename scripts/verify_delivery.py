"""Create a local-only delivery, restore exact bytes and reproduce in owned disk scratch.

Invoke through workload_budget.py. No network acquisition/provider or sibling writes.
Accepted history stays in the original workspace and is indexed, not rewritten.
"""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import shutil
import sqlite3
import subprocess
import sys
import tarfile


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--scratch', type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    scratch = args.scratch.expanduser().resolve()
    owner_root = (Path.home() / 'scratch/bank-ai-credit-monitor').resolve()
    if not scratch.is_relative_to(owner_root) or scratch == owner_root:
        parser.error('Use a new task folder below ~/scratch/bank-ai-credit-monitor/')
    archive_path = out / 'delivery-local.tar.gz'
    if archive_path.exists() or scratch.exists():
        parser.error('Fresh delivery archive and owned scratch required; preserve prior outputs')
    excluded = {'artifacts', 'corpora', '.build-loop', '__pycache__', '.git', '.venv'}
    sources = [p for p in root.rglob('*') if p.is_file()
               and not excluded.intersection(p.relative_to(root).parts)]
    inputs = [p for p in (root / 'corpora/local').rglob('*') if p.is_file()
              and '__pycache__' not in p.parts]
    files = sorted(sources + inputs)
    for path in files:
        if path.is_symlink() or path.suffix in {'.sqlite3', '.key'} or path.name == '.env':
            raise ValueError('Unexpected runtime/secret/symlink in delivery: ' + str(path))
    manifest = {
        'schema_version': 'credit-local-delivery.v1',
        'scope': 'Local source/development inputs; redistribution rights pending',
        'python': sys.version, 'sqlite': sqlite3.sqlite_version,
        'platform': platform.platform(), 'git_commit': None,
        'source_files': len(sources), 'input_files': len(inputs),
        'files': {str(p.relative_to(root)): sha(p) for p in files},
        'human_validation': 'pending',
    }
    manifest_path = out / 'delivery-manifest.json'
    manifest_path.write_text(json.dumps(manifest, indent=2) + '\n')
    with tarfile.open(archive_path, 'w:gz') as archive:
        for path in files:
            archive.add(path, arcname=str(path.relative_to(root)), recursive=False)
    (out / 'delivery-sha256.txt').write_text(
        sha(archive_path) + '  ' + archive_path.name + '\n'
        + sha(manifest_path) + '  ' + manifest_path.name + '\n')
    state = json.loads((root / '.build-loop/state.json').read_text())
    evidence = {name: row['evidence'] for name, row in state['slices'].items()
                if row['status'] == 'passed'}
    for pins in evidence.values():
        for name, expected in pins.items():
            if sha(root / name) != expected:
                raise ValueError('Accepted evidence changed: ' + name)
    (out / 'evidence-index.json').write_text(json.dumps({
        'scope': 'Prior accepted slices through S8; final S9 report separately binds this index',
        'accepted_slices': evidence, 'human_validation': 'pending',
    }, indent=2) + '\n')
    scratch.mkdir(parents=True, exist_ok=False)
    work = scratch / 'restored'
    work.mkdir()
    with tarfile.open(archive_path, 'r:gz') as archive:
        archive.extractall(work, filter='data')
    restored = {str(p.relative_to(work)): sha(p) for p in work.rglob('*') if p.is_file()}
    if restored != manifest['files']:
        raise ValueError('Restored file universe or source bytes differ')
    command = [sys.executable, 'scripts/reproduce.py', '--out', 'artifacts/clean-reproduction', '--browser']
    log = out / 'clean-reproduction.log'
    with log.open('w') as output:
        result = subprocess.run(command, cwd=work, stdout=output, stderr=subprocess.STDOUT, text=True)
    fresh = work / 'artifacts/clean-reproduction'
    if fresh.exists():
        shutil.copytree(fresh, out / 'clean-reproduction')
    receipt = {
        'command': command, 'cwd': str(work), 'exit_code': result.returncode,
        'verified_files': len(restored), 'archive_sha256': sha(archive_path),
        'delivery_manifest_sha256': sha(manifest_path),
        'log': str(log), 'log_sha256': sha(log),
        'scope': 'Clean local files/store on this host; no live model or independent human outcome',
        'human_validation': 'pending', 'scratch_retained_on_failure': str(scratch),
    }
    if result.returncode:
        (out / 'restore-verification.json').write_text(json.dumps(receipt, indent=2) + '\n')
        raise SystemExit(result.returncode)
    summary = json.loads((fresh / 'summary.json').read_text())
    if summary['status'] != 'engineering_checks_passed' or not summary['browser_exercised']:
        raise ValueError('Clean reproduction did not establish current full engineering checks')
    # This folder was created above by this invocation; never remove its parent.
    shutil.rmtree(scratch)
    receipt.update(status='passed', scratch_cleaned=True)
    receipt.pop('scratch_retained_on_failure')
    (out / 'restore-verification.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps({'status': 'passed', 'verified_files': len(restored),
                      'clean_browser_and_cli_reproduction': 'passed',
                      'scratch_cleaned': True, 'human_validation': 'pending'}))


if __name__ == '__main__':
    main()
