"""Offline duplicate triage for one USD export. Writes only exception records to stdout."""
import argparse
import csv
import io
import re
import sys
from collections import defaultdict
from pathlib import Path

from reconcile import COLUMNS, MAX_ROWS, MAX_SIZE, InvalidLedger, parse

META = ('status', 'sequence')
REPORT = ('entry_id', 'review', 'differences', 'records')
STATUS = re.compile(r'[A-Za-z][A-Za-z0-9_.-]{0,39}')
SEQUENCE = re.compile(r'[0-9]{1,18}')


def read_export(path):
    if not path.is_file() or path.suffix.lower() != '.csv':
        raise InvalidLedger('Choose a local CSV file.')
    with path.open('rb') as f:
        raw = f.read(MAX_SIZE + 1)
    if len(raw) > MAX_SIZE:
        raise InvalidLedger('File exceeds 2 MiB.')
    reader = csv.reader(io.StringIO(raw.decode('utf-8-sig'), newline=''), strict=True)
    header = next(reader, [])
    keys = set(header)
    if len(keys) != len(header) or not set(COLUMNS) <= keys <= set(COLUMNS + META):
        raise InvalidLedger('Check the five required fields and optional status and sequence.')
    for n, fields in enumerate(reader, 1):
        if n > MAX_ROWS or len(header) != len(fields):
            raise InvalidLedger(f'Check record length or count at record {n}.')
        yield dict(zip(header, fields))


def review(rows):
    groups = defaultdict(list)
    for n, row in enumerate(rows, 1):
        if n > MAX_ROWS:
            raise InvalidLedger('More than 10,000 records.')
        code, kind, cents, link = parse({k: row[k] for k in COLUMNS}, n)
        status, seq = (row.get(k, '') for k in META)
        if (status and not STATUS.fullmatch(status)) or (seq and not SEQUENCE.fullmatch(seq)):
            raise InvalidLedger(f'Check status or sequence in record {n}.')
        groups[code].append((n, kind, cents, link, status, seq))
    if not groups:
        raise InvalidLedger('No records.')
    result = []
    for code, group in sorted(groups.items()):
        if len(group) == 1:
            continue
        labels = ('kind', 'amount', 'original_id', 'status', 'sequence')
        changes = [name for j, name in enumerate(labels, 1)
                   if len({r[j] for r in group}) > 1]
        if any(k in changes for k in ('kind', 'amount', 'original_id', 'status')):
            bucket = 'conflict'
        elif any(not r[4] or not r[5] for r in group):
            bucket = 'ambiguous'
        elif 'sequence' in changes:
            bucket = 'sequence_change'
        else:
            bucket = 'possible_replay'
        result.append((code, bucket, '|'.join(changes), '|'.join(str(r[0]) for r in group)))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv', type=Path)
    try:
        result = review(read_export(parser.parse_args().csv))
    except (csv.Error, ValueError, OSError):
        print('Invalid export. Check the local file and column rules. No report written.', file=sys.stderr)
        return 2
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(REPORT)
    writer.writerows(result)
    return 0


if __name__ == '__main__':
    sys.exit(main())
