"""Exercise the controller through its CLI on isolated disk workspaces."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'scripts/build_loop.py'
SCRATCH = Path.home() / 'scratch/bank-ai-credit-monitor/loop-controller-tests'
PINS = ['AGENTS.md', 'GLOSSARY.md', 'docs/specs/product.md', 'ARCHITECTURE.md',
        'DATA-AND-EVALUATION.md', 'BUILD-PLAN.md', 'docs/implementation/LOOP.md',
        'docs/implementation/queue.json', '.agents/skills/credit-implementation-loop/SKILL.md',
        'scripts/build_loop.py']


class ControllerTest(unittest.TestCase):
    def setUp(self):
        SCRATCH.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=SCRATCH)
        self.root = Path(self.temp.name)
        self.addCleanup(self.temp.cleanup)
        for name in PINS:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, path)
        qpath = self.root / 'docs/implementation/queue.json'
        q = json.loads(qpath.read_text())
        q['slices'] = q['slices'][:2]
        qpath.write_text(json.dumps(q))
        self.run_cli('init', '--owner', 'thread:owner')

    def run_cli(self, *args, ok=True):
        result = subprocess.run([sys.executable, str(SCRIPT), '--root', str(self.root), *args],
                                capture_output=True, text=True)
        if ok:
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        return result.stderr

    def report(self, slice_id='S1'):
        folder = self.root / 'artifacts/loop' / slice_id / 'attempt-1'
        folder.mkdir(parents=True, exist_ok=True)
        source = folder / 'source.txt'
        source.write_text('test-only source snapshot; not application evidence\n')
        log = folder / 'check.log'
        log.write_text('controller test fixture; not actual credit-product test output\n')
        q = json.loads((self.root / 'docs/implementation/queue.json').read_text())
        row = next(r for r in q['slices'] if r['id'] == slice_id)
        rel = lambda p: str(p.relative_to(self.root))
        data = {'slice_id': slice_id, 'summary': 'Controller test only',
                'covered_criteria': row['criteria'], 'human_validation': 'pending',
                'limitations': ['Synthetic controller test, no app built'],
                'source_snapshot': rel(source),
                'artifacts': {rel(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in [source, log]},
                'checks': [{'command': 'test fixture', 'exit_code': 0, 'log': rel(log)}]}
        path = folder / 'report.json'
        path.write_text(json.dumps(data))
        return path, data

    def finish(self, slice_id='S1'):
        path, _ = self.report(slice_id)
        return self.run_cli('finish', '--owner', 'thread:owner', '--report', str(path.relative_to(self.root)))

    def test_dependency_resume_and_no_foreign_claim(self):
        self.assertEqual(self.run_cli('status')['eligible'], ['S1'])
        self.assertIn('bound owner', self.run_cli('claim', '--owner', 'foreign', ok=False))
        self.assertEqual(self.run_cli('claim', '--owner', 'thread:owner')['slice']['id'], 'S1')
        self.assertTrue(self.run_cli('claim', '--owner', 'thread:owner')['resumed'])
        # No second slice is selected until the first's evidence is accepted.
        self.assertEqual(self.run_cli('status')['eligible'], [])
        self.assertEqual(self.finish()['eligible'], ['S2'])

    def test_init_cannot_reset_history(self):
        self.run_cli('claim', '--owner', 'thread:owner')
        self.run_cli('init', '--owner', 'thread:owner', ok=False)
        self.assertEqual(self.run_cli('status')['active']['slice_id'], 'S1')

    def test_changed_artifact_cannot_finish_or_verify(self):
        self.run_cli('claim', '--owner', 'thread:owner')
        path, report = self.report()
        artifact = self.root / report['checks'][0]['log']
        artifact.write_text('tampered')
        self.run_cli('finish', '--owner', 'thread:owner', '--report', str(path.relative_to(self.root)), ok=False)
        self.assertEqual(self.run_cli('status')['slices']['S1']['status'], 'running')
        self.finish()
        artifact.write_text('tampered after acceptance')
        self.run_cli('check', ok=False)

    def test_failed_command_or_missing_criterion_cannot_pass(self):
        self.run_cli('claim', '--owner', 'thread:owner')
        path, report = self.report()
        report['checks'][0]['exit_code'] = 1
        path.write_text(json.dumps(report))
        self.run_cli('finish', '--owner', 'thread:owner', '--report', str(path.relative_to(self.root)), ok=False)
        report['checks'][0]['exit_code'] = 0
        report['covered_criteria'] = []
        path.write_text(json.dumps(report))
        self.run_cli('finish', '--owner', 'thread:owner', '--report', str(path.relative_to(self.root)), ok=False)

    def test_one_corrective_pass_survives_restarts(self):
        self.run_cli('claim', '--owner', 'thread:owner')
        s = self.run_cli('fail', '--owner', 'thread:owner', '--reason', 'first check failed')
        self.assertEqual(s['slices']['S1']['corrective_passes_used'], 1)
        self.assertEqual(self.run_cli('status')['phase'], 'running')
        self.run_cli('fail', '--owner', 'thread:owner', '--reason', 'repair check failed')
        self.assertEqual(self.run_cli('status')['phase'], 'blocked')
        self.run_cli('unblock', '--slice', 'S1', '--reason', 'just retry', ok=False)
        self.assertIsNone(self.run_cli('status')['active'])

    def test_pause_and_interrupted_recovery_preserve_work(self):
        self.run_cli('claim', '--owner', 'thread:owner')
        path, _ = self.report()
        self.run_cli('pause')
        self.run_cli('claim', '--owner', 'thread:owner', ok=False)
        self.run_cli('finish', '--owner', 'thread:owner', '--report', str(path.relative_to(self.root)), ok=False)
        self.run_cli('recover', '--owner', 'foreign', '--reason', 'steal', ok=False)
        self.run_cli('recover', '--owner', 'thread:owner', '--reason', 'confirmed prior run exited')
        self.assertTrue(path.exists())
        self.run_cli('resume')
        self.assertEqual(self.run_cli('claim', '--owner', 'thread:owner')['slice']['id'], 'S1')

    def test_contract_drift_blocks_work_but_can_pause(self):
        with (self.root / 'ARCHITECTURE.md').open('a') as f:
            f.write('\nchanged contract\n')
        self.run_cli('claim', '--owner', 'thread:owner', ok=False)
        self.run_cli('pause')

    def test_paths_and_symlinks_cannot_escape_evidence(self):
        self.run_cli('claim', '--owner', 'thread:owner')
        self.run_cli('finish', '--owner', 'thread:owner', '--report', '../outside.json', ok=False)
        path, data = self.report()
        name = data['checks'][0]['log']
        (self.root / name).unlink()
        (self.root / name).symlink_to(ROOT / 'README.md')
        data['artifacts'][name] = hashlib.sha256((ROOT / 'README.md').read_bytes()).hexdigest()
        path.write_text(json.dumps(data))
        self.run_cli('finish', '--owner', 'thread:owner', '--report', str(path.relative_to(self.root)), ok=False)

    def test_terminal_engineering_keeps_humans_pending(self):
        for sid in ['S1', 'S2']:
            self.run_cli('claim', '--owner', 'thread:owner')
            result = self.finish(sid)
        self.assertEqual(result['phase'], 'engineering_complete_human_validation_pending')
        self.assertTrue(all(g['status'] == 'pending' for g in result['human_gates']))
        self.assertIsNone(result['active'])

    def test_concurrent_claims_only_create_one_active_claim(self):
        commands = [[sys.executable, str(SCRIPT), '--root', str(self.root),
                     'claim', '--owner', 'thread:owner'] for _ in range(6)]
        workers = [subprocess.Popen(c, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                   for c in commands]
        results = []
        for worker in workers:
            output, error = worker.communicate(timeout=15)
            self.assertEqual(worker.returncode, 0, error)
            results.append(json.loads(output))
        self.assertEqual(sum(not r['resumed'] for r in results), 1)
        self.assertTrue(all(r['active']['slice_id'] == 'S1' for r in results))
        events = self.run_cli('status')['history']
        self.assertEqual(sum(e['command'] == 'claim' for e in events), 1)

    def test_schedule_binding_cannot_change_owner_or_duplicate(self):
        self.run_cli('bind', '--task-id', 't1', '--thread-id', 'foreign', '--next-run', 'later', ok=False)
        self.run_cli('bind', '--task-id', 't1', '--thread-id', 'thread:owner', '--next-run', 'later')
        self.run_cli('bind', '--task-id', 't2', '--thread-id', 'thread:owner', '--next-run', 'later', ok=False)
        self.assertEqual(self.run_cli('status')['schedule']['id'], 't1')


if __name__ == '__main__':
    unittest.main()
