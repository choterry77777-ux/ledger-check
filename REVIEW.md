# When one ID points to two amounts

Records 2 and 3 in this [made-up export](examples/processor.csv) show a $3 pending credit and a $4 settled credit for P-042. Should the shop record $3, $4, or both? The processor's definition of an ID decides that. The [review CSV](examples/review.csv) flags the two records together so a bookkeeper can check the original event history.

Run from the repository root with Python 3.9 or later. The script uses the standard library and makes no network calls. Use a fresh output file and keep private exports off GitHub.

```sh
python3 review_ids.py examples/processor.csv
python3 review_ids.py examples/orders.csv
python3 -m unittest -v
```

Use the five [ledger columns](README.md) for one USD account. Add either or both optional columns. A supplied `status` must begin with an ASCII letter and use at most 40 letters, digits, periods, hyphens or underscores. A supplied `sequence` is a label of up to 18 digits. Comparisons preserve case and leading zeroes. Amounts are compared in whole cents. Each optional value can be blank. Input is a UTF-8 CSV up to 2 MiB and 10,000 data records.

| Review flag | When it appears |
| --- | --- |
| conflict | The amount, status, kind or original credit ID differs. The differences column lists every field that changed, including sequence. |
| ambiguous | All of those fields match, but a status or sequence is missing. |
| sequence_change | The only difference is a change in sequence, with complete metadata. |
| possible_replay | Everything matches, including the supplied status and sequence. Check the processor's replay rules before removing anything. |

One row per repeated ID, sorted by ID. Record numbers start at 1 after the header. A pipe separates record numbers and changed field names. Shuffling the input changes the source positions but preserves the flags. The five-row example in the original tool has no event history, so this review marks P-042 as ambiguous.

Review is a separate step from reconciliation. It never selects a winning record, deletes rows, checks refund eligibility or calculates a payout. A header alone means no repeated IDs were found. Invalid input exits with code 2 before any report rows are emitted. If the processor uses a different schema, [describe a case using made-up rows](https://cholab.kr/make/en/#order-duplicates).
