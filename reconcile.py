"""Reconcile a single complete USD ledger offline. Uses only Python's standard library."""
import argparse
import csv
import io
import json
from pathlib import Path
import re
import sys

COLUMNS = ('entry_id', 'kind', 'currency', 'amount', 'original_id')
MAX_SIZE = 2 * 1024 * 1024
MAX_ROWS = 10_000
ENTRY_ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9._:-]{0,63}')
AMOUNT = re.compile(r'(0|[1-9][0-9]{0,11})(?:[.]([0-9]{1,2}))?')


class InvalidLedger(ValueError):
    """Safe to display. The message contains no field values."""


def unique_object(pairs):
    record = dict(pairs)
    if len(pairs) != len(record):
        raise InvalidLedger('Repeated field in a JSON object.')
    return record


def read_rows(path):
    if path.suffix.lower() not in {'.json', '.csv'} or not path.is_file():
        raise InvalidLedger('Choose a local CSV or JSON file.')
    with path.open('rb') as stream:
        raw = stream.read(MAX_SIZE + 1)
    if len(raw) > MAX_SIZE:
        raise InvalidLedger('The file exceeds 2 MiB.')
    try:
        text = raw.decode('utf-8-sig')
        if path.suffix.lower() == '.json':
            data = json.loads(text, object_pairs_hook=unique_object)
            if not isinstance(data, list):
                raise InvalidLedger('Expected a JSON array of objects.')
        else:
            reader = csv.reader(io.StringIO(text, newline=''), strict=True)
            headers = next(reader, [])
            if len(headers) != len(COLUMNS) or set(headers) != set(COLUMNS):
                raise InvalidLedger('Check the five CSV column names.')
            data = []
            for number, fields in enumerate(reader, 1):
                if number > MAX_ROWS:
                    raise InvalidLedger('The file exceeds 10,000 records.')
                if len(fields) != len(COLUMNS):
                    raise InvalidLedger(f'Record {number} has the wrong field count.')
                data.append(dict(zip(headers, fields)))
    except InvalidLedger:
        raise
    except (ValueError, csv.Error, RecursionError) as exc:
        raise InvalidLedger('Could not parse a UTF-8 CSV or JSON file.') from exc
    return data


def money(cents):
    sign = '-' if cents < 0 else ''
    units, change = divmod(abs(cents), 100)
    return f'{sign}{units}.{change:02d}'


def parse(row, number):
    def reject(why):
        raise InvalidLedger(f'Record {number}: {why}.')
    if not isinstance(row, dict) or set(row) != set(COLUMNS):
        reject('expected exactly five fields')
    if not all(isinstance(v, str) for v in row.values()):
        reject('use strings for every field')
    code, kind, unit, amount, link = (row[key] for key in COLUMNS)
    if not ENTRY_ID.fullmatch(code):
        reject('invalid entry ID')
    if unit != 'USD':
        reject('only a single USD ledger is supported')
    if kind not in {'credit', 'refund'}:
        reject('unknown kind')
    if kind == 'credit' and link:
        reject('leave original_id empty for credits')
    if kind == 'refund' and not ENTRY_ID.fullmatch(link):
        reject('refund needs its original credit ID')
    parts = AMOUNT.fullmatch(amount)
    if not parts:
        reject('amount must be a positive decimal with at most two decimal places')
    cents = int(parts[1]) * 100 + int((parts[2] or '').ljust(2, '0'))
    if cents == 0:
        reject('zero is not a positive amount')
    return code, kind, cents, link


def reconcile(records):
    if not 1 <= len(records) <= MAX_ROWS:
        raise InvalidLedger('Expected 1 to 10,000 records.')
    first, credits, refunds = {}, {}, []
    raw = 0
    for pos, row in enumerate(records, 1):
        code, kind, cents, link = parse(row, pos)
        raw += cents if kind == 'credit' else -cents
        event = (kind, cents, link)
        if code in first:
            previous, previous_pos = first[code]
            if event != previous:
                raise InvalidLedger(f'Records {previous_pos} and {pos} conflict on one ID.')
            continue
        first[code] = (event, pos)
        if kind == 'credit':
            credits[code] = cents
        else:
            refunds.append((link, cents, pos))
    # Refunds can be exported earlier than their corresponding credits.
    returned = {}
    for link, cents, pos in refunds:
        if link not in credits:
            raise InvalidLedger(f'Record {pos} refers to a missing credit.')
        returned[link] = returned.get(link, 0) + cents
        if returned[link] > credits[link]:
            raise InvalidLedger(f'Refunds through record {pos} exceed one credit.')
    gross, refunded = sum(credits.values()), sum(returned.values())
    net = gross - refunded
    return {
        'currency': 'USD', 'records': len(records), 'unique_entries': len(first),
        'duplicate_records': len(records) - len(first), 'raw_signed_total': money(raw),
        'duplicate_adjustment': money(net - raw), 'credits': money(gross),
        'refunds': money(refunded), 'net': money(net),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', type=Path, help='CSV file or JSON array of entries')
    args = parser.parse_args()
    try:
        result = reconcile(read_rows(args.file))
    except InvalidLedger as exc:
        print(f'Check stopped. {exc}', file=sys.stderr)
        return 2
    except OSError:
        print('Check stopped. Could not read the file.', file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
