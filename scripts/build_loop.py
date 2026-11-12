#!/usr/bin/env python3
"""Local coordination/evidence ledger. T3, not this script, runs the build agent."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import tempfile


class LoopError(Exception):
    pass


def stamp():
    return datetime.now(timezone.utc).isoformat()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=path.name + '.', dir=path.parent)
    try:
        with os.fdopen(fd, 'w') as handle:
            json.dump(value, handle, indent=2)
            handle.write('\n')
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(name, path)
        parent_fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(parent_fd)
        finally:
            os.close(parent_fd)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def local_path(root, name):
    if not isinstance(name, str) or not name or Path(name).is_absolute():
        raise LoopError('Expected relative project path')
    path = (root / name).resolve()
    if not path.is_relative_to(root):
        raise LoopError('Path escapes project root')
    return path


def load_queue(root):
    queue = json.loads((root / 'docs/implementation/queue.json').read_text())
    rows = queue['slices']
    seen = set()
    if queue.get('schema_version') != 1 or queue.get('model') != 'gpt-6.1-sol':
        raise LoopError('Unexpected queue version or model')
    for row in rows:
        if row['id'] in seen or not set(row['depends_on']) <= seen:
            raise LoopError('Duplicate, forward or cyclic slice dependency')
        if not row['criteria'] or not row['outcome']:
            raise LoopError('Slice lacks acceptance coverage/outcome')
        seen.add(row['id'])
    if not rows or queue.get('max_corrective_passes_per_slice') != 1:
        raise LoopError('Expected nonempty queue and one corrective pass')
    return queue


def pinned_files():
    return ['AGENTS.md', 'GLOSSARY.md', 'docs/specs/product.md', 'ARCHITECTURE.md',
            'DATA-AND-EVALUATION.md', 'BUILD-PLAN.md', 'docs/implementation/LOOP.md',
            'docs/implementation/queue.json', '.agents/skills/credit-implementation-loop/SKILL.md',
            'scripts/build_loop.py']


def verify_pins(root, state):
    for name, expected in state['contract_hashes'].items():
        path = local_path(root, name)
        if not path.is_file() or digest(path) != expected:
            raise LoopError('Contract drift: ' + name + '; reconcile with user intent before resume')


def eligible(queue, state):
    return [r for r in queue['slices'] if state['slices'][r['id']]['status'] == 'pending'
            and all(state['slices'][d]['status'] == 'passed' for d in r['depends_on'])]


def status(queue, state):
    if state['paused']:
        phase = 'paused'
    elif state['active']:
        phase = 'running'
    elif eligible(queue, state):
        phase = 'ready'
    elif all(s['status'] == 'passed' for s in state['slices'].values()):
        phase = 'engineering_complete_human_validation_pending'
    else:
        phase = 'blocked'
    return {**state, 'phase': phase, 'eligible': [r['id'] for r in eligible(queue, state)],
            'human_gates': queue['human_gates']}


def owned(state, owner):
    if not state['active'] or state['active']['owner'] != owner:
        raise LoopError('Not the active slice owner')
    return state['slices'][state['active']['slice_id']]


def validate_report(root, report_name, row):
    path = local_path(root, report_name)
    report = json.loads(path.read_text())
    if report['slice_id'] != row['id'] or not report.get('summary', '').strip():
        raise LoopError('Report must describe the active slice')
    if not set(row['criteria']) <= set(report['covered_criteria']):
        raise LoopError('Report omits required acceptance coverage')
    if report.get('human_validation') != 'pending' or not isinstance(report.get('limitations'), list):
        raise LoopError('Report must preserve pending human validation and limitations')
    if not report.get('checks') or not report.get('artifacts'):
        raise LoopError('Report needs actual command logs and artifact hashes')
    evidence_prefix = 'artifacts/loop/' + row['id'] + '/'
    evidence_root = (root / evidence_prefix).resolve()
    if not path.is_relative_to(evidence_root):
        raise LoopError('Report must live in its slice evidence directory')
    pins = {}
    for name, expected in report['artifacts'].items():
        artifact = local_path(root, name)
        if not artifact.is_relative_to(evidence_root):
            raise LoopError('Accepted artifacts must be retained in slice evidence directory')
        if not artifact.is_file() or artifact.stat().st_size == 0 or digest(artifact) != expected:
            raise LoopError('Missing, empty or changed artifact: ' + name)
        pins[name] = expected
    snapshot = report.get('source_snapshot')
    if snapshot not in pins:
        raise LoopError('Pin a reproducible implementation source snapshot in artifacts')
    for check in report['checks']:
        if type(check.get('exit_code')) is not int or check['exit_code'] != 0 or not check.get('command', '').strip():
            raise LoopError('A failed or unspecified command cannot pass')
        if check.get('log') not in pins:
            raise LoopError('Every check needs a retained, hashed nonempty log')
    pins[report_name] = digest(path)
    return report, pins


@contextmanager
def locked(root):
    directory = root / '.build-loop'
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / 'lock').open('a') as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        yield directory / 'state.json'


def operate(root, args):
    queue = load_queue(root)
    with locked(root) as path:
        if args.command == 'init':
            if path.exists():
                raise LoopError('State already exists; do not reset execution history')
            state = {'schema_version': 1, 'created_at': stamp(), 'updated_at': stamp(),
                     'owner_thread': args.owner, 'paused': False, 'active': None, 'schedule': None,
                     'contract_hashes': {p: digest(local_path(root, p)) for p in pinned_files()},
                     'slices': {r['id']: {'status': 'pending', 'corrective_passes_used': 0,
                               'evidence': {}, 'reason': None} for r in queue['slices']}, 'history': []}
            atomic_json(path, state)
            return status(queue, state)
        state = json.loads(path.read_text())
        if args.command in ('status', 'check'):
            verify_pins(root, state)
            if args.command == 'check':
                for row in state['slices'].values():
                    for name, expected in row['evidence'].items():
                        if digest(local_path(root, name)) != expected:
                            raise LoopError('Accepted evidence changed: ' + name)
            return status(queue, state)
        if args.command not in ('pause', 'bind'):
            verify_pins(root, state)
        if args.command == 'claim':
            if state['paused']:
                raise LoopError('Loop paused')
            if args.owner != state['owner_thread']:
                raise LoopError('Claim must use bound owner thread')
            if state['active']:
                owned(state, args.owner)
                row = next(r for r in queue['slices'] if r['id'] == state['active']['slice_id'])
                return {'resumed': True, 'slice': row, 'active': state['active']}
            candidates = eligible(queue, state)
            if not candidates:
                return status(queue, state)
            row = candidates[0]
            state['active'] = {'owner': args.owner, 'slice_id': row['id'], 'claimed_at': stamp()}
            state['slices'][row['id']]['status'] = 'running'
        elif args.command == 'finish':
            entry = owned(state, args.owner)
            if state['paused']:
                raise LoopError('Cannot finish while paused; checkpoint and stop')
            row = next(r for r in queue['slices'] if r['id'] == state['active']['slice_id'])
            report, pins = validate_report(root, args.report, row)
            entry.update(status='passed', evidence=pins, report=args.report, summary=report['summary'], reason=None)
            state['active'] = None
        elif args.command in ('fail', 'block'):
            entry = owned(state, args.owner)
            entry['reason'] = args.reason
            if args.command == 'fail':
                if entry['corrective_passes_used'] == 0:
                    entry['corrective_passes_used'] = 1
                else:
                    entry['status'] = 'blocked'
                    state['active'] = None
            else:
                entry['status'] = 'blocked'
                state['active'] = None
        elif args.command == 'recover':
            entry = owned(state, args.owner)
            entry.update(status='pending', reason=args.reason)
            state['active'] = None
        elif args.command == 'unblock':
            entry = state['slices'][args.slice]
            if entry['status'] != 'blocked':
                raise LoopError('Slice is not blocked')
            if entry['corrective_passes_used'] >= 1:
                raise LoopError('Repair allowance consumed; user-directed reconciliation required')
            entry.update(status='pending', reason=args.reason)
        elif args.command == 'bind':
            if args.thread_id != state['owner_thread']:
                raise LoopError('Schedule must bind existing owner thread')
            if state['schedule'] and state['schedule']['id'] != args.task_id:
                raise LoopError('Do not bind a replacement schedule without reconciling the original')
            state['schedule'] = {'id': args.task_id, 'thread_id': args.thread_id, 'next_run_at': args.next_run}
        elif args.command in ('pause', 'resume'):
            state['paused'] = args.command == 'pause'
        else:
            raise LoopError('Unknown command')
        state['updated_at'] = stamp()
        state['history'].append({'at': stamp(), 'command': args.command, 'owner': getattr(args, 'owner', None),
                                 'reason': getattr(args, 'reason', None), 'active': state['active']})
        atomic_json(path, state)
        result = status(queue, state)
        if args.command == 'claim':
            result = {'resumed': False, 'slice': row, 'active': state['active']}
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    sub = parser.add_subparsers(dest='command', required=True)
    for command in ['status', 'check', 'pause', 'resume']:
        sub.add_parser(command)
    for command in ['init', 'claim', 'finish', 'fail', 'block', 'recover']:
        child = sub.add_parser(command)
        child.add_argument('--owner', required=True)
        if command == 'finish':
            child.add_argument('--report', required=True)
        if command in ('fail', 'block', 'recover'):
            child.add_argument('--reason', required=True)
    child = sub.add_parser('unblock')
    child.add_argument('--slice', required=True)
    child.add_argument('--reason', required=True)
    child = sub.add_parser('bind')
    child.add_argument('--task-id', required=True)
    child.add_argument('--thread-id', required=True)
    child.add_argument('--next-run', required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(operate(args.root.resolve(), args), indent=2))
    except (LoopError, OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(2, str(exc) + '\n')


if __name__ == '__main__':
    main()
