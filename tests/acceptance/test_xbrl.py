"""Real SEC extract with deliberately mutated inputs for negative tests."""
import unittest

from credit_monitor import xbrl


class CrossCheck(unittest.TestCase):
    def setUp(self):
        self.facts = xbrl.load_extract()['facts']
        self.inputs = xbrl.reported_inputs()

    def test_coverage(self):
        rows = xbrl.check(self.inputs, self.facts)
        self.assertEqual(len(rows), 19)
        self.assertEqual([r['status'] for r in rows].count('no tag'), 17)
        self.assertEqual({r['field'] for r in rows if r['status'] == 'matched'},
                         {'operating_cash_flow', 'capital_expenditures'})
        self.assertTrue(all(r['reason'] for r in rows if r['status'] == 'no tag'))

    def test_planted_digit_is_reviewed_and_preserved(self):
        item = next(i for i in self.inputs if i['field'] == 'operating_cash_flow')
        item['reported'] = '111483000000'
        row, = xbrl.check([item], self.facts)
        self.assertEqual(row['status'], 'review')
        self.assertEqual(row['reported'], '111483000000')
        self.assertEqual(row['values'], [111482000000])
        self.assertEqual(item['reported'], row['reported'])

    def test_context_and_duplicate_conflicts(self):
        item = next(i for i in self.inputs if i['field'] == 'capital_expenditures')
        for key in ('issuer', 'accession', 'start', 'end', 'unit', 'filed', 'tag'):
            with self.subTest(key=key):
                row, = xbrl.check([{**item, key: 'wrong'}], self.facts)
                self.assertEqual(row['status'], 'review')
        fact = next(f for f in self.facts if f['tag'] == item['tag'])
        row, = xbrl.check([item], self.facts + [dict(fact, value=0)])
        self.assertEqual(row['status'], 'review')

    def test_missing_mapped_fact_is_not_a_pass(self):
        rows = xbrl.check(self.inputs, [])
        self.assertEqual([r['reason'] for r in rows if r['status'] == 'review'],
                         ['missing context', 'missing context'])

    def test_download_requires_contact(self):
        from credit_monitor.evidence import CreditError
        with self.assertRaises(CreditError):
            xbrl.fetch_companyfacts(xbrl.CIK, 'unused', None)

    def test_unexpected_telus_evidence(self):
        extra = dict(self.facts[0], issuer=xbrl.TELUS, accession=xbrl.UNTAGGED_ACCESSION)
        rows = xbrl.check(self.inputs, self.facts + [extra])
        self.assertEqual([r['status'] for r in rows[:17]], ['review'] * 17)

    def test_calculation_mutation_and_cli_errors(self):
        import json
        import subprocess
        import sys
        from tempfile import TemporaryDirectory
        from pathlib import Path

        def audit(*args):
            return subprocess.run([sys.executable, '-m', 'credit_monitor.xbrl', *args],
                                  capture_output=True, text=True)

        with TemporaryDirectory() as folder:
            path = Path(folder) / 'calculation.json'
            self.assertEqual(audit('--companyfacts', path).returncode, 2)
            data = json.loads((xbrl.ROOT / 'apple-fy2025-inputs.json').read_text())
            for target in ('selected', 'fact'):
                part = data['inputs']['operating_cash_flow']
                obj = part if target == 'selected' else part['fact']
                original = obj['value']
                obj['value'] = '111483000000'
                path.write_text(json.dumps(data))
                result = audit('--calculation', path)
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertEqual(json.loads(result.stdout)['rows'][-2]['status'], 'review')
                obj['value'] = original
