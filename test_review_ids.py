from itertools import permutations
from pathlib import Path
from tempfile import TemporaryDirectory
import csv
import random
import unittest

from reconcile import InvalidLedger
from review_ids import REPORT, read_export, review

EX = Path(__file__).parent / 'examples'


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.rows = list(read_export(EX / 'processor.csv'))

    def test_report(self):
        with (EX / 'review.csv').open() as f:
            self.assertEqual(list(csv.reader(f)), [list(REPORT)] + [list(x) for x in review(self.rows)])

    def test_unknown_history(self):
        expected = ('P-042', 'ambiguous', '')
        permutations_seen = 0
        for order in permutations(read_export(EX / 'orders.csv')):
            row, = review(order)
            self.assertEqual(row[:3], expected)
            self.assertEqual(row[3], '|'.join(str(i) for i, r in enumerate(order, 1)
                                              if r['entry_id'] == row[0]))
            permutations_seen += 1
        self.assertEqual(permutations_seen, 120)

    def test_changes(self):
        a = self.rows[1]
        for field, value in (('status', 'settled'), ('amount', '3.01'), ('status', '')):
            self.assertEqual(review([a, dict(a, **{field: value}), a]),
                             [('P-042', 'conflict', field, '1|2|3')])
        b = self.rows[4]
        self.assertEqual(review([b, dict(b, original_id='P-041')])[0][1:3],
                         ('conflict', 'original_id'))

    def test_missing_metadata(self):
        for name in ('sequence', 'status'):
            r = dict(self.rows[0], **{name: ''})
            self.assertEqual(review([r, r])[0][1], 'ambiguous')

    def test_shuffled(self):
        def flags(rows):
            return [r[:3] for r in review(rows)]
        expected = flags(self.rows)
        rng = random.Random(55)
        for _ in range(1000):
            rng.shuffle(self.rows)
            self.assertEqual(flags(self.rows), expected)

    def test_limits(self):
        row = self.rows[0]
        self.assertTrue(review([row]*10000)[0][3].endswith('|10000'))
        for data in ([], [row]*10001, [dict(row, status='=8-2')],
                     [dict(row, sequence='1.5')], [dict(row, entry_id='@XX')]):
            with self.assertRaises(InvalidLedger):
                review(data)

    def test_bad_csv(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 't.csv'
            for data in ['entry_id,kind,currency,amount,original_id,status,status\n',
                         'entry_id,kind,currency,amount,original_id\nX,credit,USD,1\n']:
                path.write_text(data)
                with self.assertRaises(InvalidLedger):
                    review(read_export(path))


if __name__ == '__main__':
    unittest.main()
