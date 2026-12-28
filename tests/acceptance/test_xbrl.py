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
