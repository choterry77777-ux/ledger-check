"""Run with python3 -m unittest -v from this directory."""
import itertools
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from reconcile import InvalidLedger, read_rows, reconcile

HERE = Path(__file__).resolve().parent
EXAMPLE = HERE / 'examples'


def credit(code='a', amount='5.00'):
    return dict(entry_id=code, kind='credit', currency='USD', amount=amount, original_id='')


def refund(code='r', amount='1.00', ref='a'):
    return dict(credit(code, amount), kind='refund', original_id=ref)


class Totals(unittest.TestCase):
    def test_golden_csv_and_json(self):
        expected = json.loads((EXAMPLE / 'result.json').read_text())
        for ext in ('csv', 'json'):
            with self.subTest(ext=ext):
                rows = read_rows(EXAMPLE / ('orders.' + ext))
                self.assertEqual(reconcile(rows), expected)
                self.assertEqual(expected['net'], '17.00')

    def test_all_orders_of_five_records(self):
        rows = read_rows(EXAMPLE / 'orders.csv')
        result = reconcile(rows)
        for perm in itertools.permutations(rows):
            self.assertEqual(reconcile(perm), result)

    def test_cents_and_normalized_duplicates(self):
        x = reconcile([credit('a', '0.10'), credit('a', '0.1'), credit('b', '0.20')])
        self.assertEqual((x['duplicate_records'], x['net']), (1, '0.30'))

    def test_duplicate_refund_is_reversed_once(self):
        x = reconcile([credit(), refund(), refund()])
        self.assertEqual((x['raw_signed_total'], x['duplicate_adjustment'], x['net']),
                         ('3.00', '1.00', '4.00'))

    def test_equal_amounts_different_ids_both_count(self):
        self.assertEqual(reconcile([credit('a'), credit('b')])['net'], '10.00')

    def test_partial_refunds_can_reach_zero(self):
        x = reconcile([refund('i', '2'), refund('j', '3'), credit()])
        self.assertEqual(x['net'], '0.00')

    def test_refund_must_be_covered_by_its_credit(self):
        for rows in ([refund()], [credit(), refund('i', '4'), refund('j', '2')],
                     [credit(), credit('b'), refund('r', '5.01')],
                     [refund('r', '0.2', 'r')]):
            with self.assertRaises(InvalidLedger):
                reconcile(rows)

    def test_conflicting_ids_never_silently_collapse(self):
        for rows in ([credit(), credit('a', '6.00')], [credit(), refund('a')],
                     [credit(), credit('b'), refund(), refund(ref='b')]):
            with self.assertRaises(InvalidLedger):
                reconcile(rows)

    def test_reject_invalid_amounts(self):
        for v in (0, True, None, 0.5, ' 1', '01', '', '0', '-5', '1.000', 'NaN',
                  '1000000000000', '1.', '.1', '0.00', '1e3', '+4', '9,00'):
            with self.subTest(amount=v), self.assertRaises(InvalidLedger):
                reconcile([credit('a', v)])

    def test_reject_invalid_records(self):
        for v in ({}, {'amount': '1'}, 'raw', dict(credit(), original_id='a'),
                  dict(credit(), currency='EUR'), dict(credit(), kind='sale'),
                  credit('=SUM(10)'), credit('a' * 65), dict(credit(), extra='1')):
            with self.assertRaises(InvalidLedger):
                reconcile([v])
        for rows in ([], [credit()] * 10001):
            with self.assertRaises(InvalidLedger):
                reconcile(rows)

    def test_invalid_file_stops_before_result(self):
        with TemporaryDirectory() as d:
            for name, raw in [('bad.csv', b'entry_id,kind,kind,currency,amount,original_id'),
                              ('bad.csv', b'entry_id,kind,currency,amount,original_id\na,credit,USD,1,,"x"'),
                              ('bad.csv', b'entry_id,kind,currency,amount,original_id\n"unclosed'),
                              ('bad.json', b'[{"kind":1, "kind":2}]'),
                              ('bad.json', b'{}'), ('bad.json', b'\xff'),
                              ('large.json', b'x' * (2 * 1024 * 1024 + 1))]:
                p = Path(d) / name
                p.write_bytes(raw)
                with self.assertRaises(InvalidLedger):
                    read_rows(p)

    def test_utf8_bom_crlf_and_column_order(self):
        with TemporaryDirectory() as d:
            p = Path(d) / 'test.csv'
            p.write_bytes(b'\xef\xbb\xbfamount,entry_id,kind,currency,original_id\r\n1,X,credit,USD,\r\n')
            self.assertEqual(reconcile(read_rows(p))['net'], '1.00')

    def test_cli_rejects_conflict_without_echoing_identifiers(self):
        out = subprocess.run([sys.executable, str(HERE / 'reconcile.py'),
                              str(EXAMPLE / 'conflict.json')], text=True, capture_output=True)
        self.assertEqual(out.returncode, 2)
        self.assertEqual(out.stdout, '')
        self.assertIn('conflict', out.stderr)
        self.assertNotIn('P-042', out.stderr)


if __name__ == '__main__':
    unittest.main()
