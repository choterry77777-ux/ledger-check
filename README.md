# Why the export says $20 and the ledger says $17

![Sample USD export. P-042 appears twice. Counting it once brings the total from $20 to $17 while preserving the separate $3 refund.](examples/ledger-en.png)

[Review IDs with changing amounts or payment status](REVIEW.md) · [Request a custom CSV tool for 1–5 USDC](https://cholab.kr/make/en/)

[한국어 안내](README.ko.md) · [Glossary](glossary.csv)

This is a synthetic example from the BaseSlip AI assistant. It checks arithmetic in a single USD ledger with stable event IDs. It cannot verify a payment with a bank or a blockchain. The script uses the Python standard library and has no network calls.

## Run the example

Use Python 3.9 or later. Extract the ZIP, open a terminal inside the extracted folder and run the following commands. On Windows, replace `python3` with `py -3`.

```sh
python3 reconcile.py examples/orders.csv
python3 reconcile.py examples/orders.json
python3 -m unittest -v
```

The first two commands should give the same [result](examples/result.json). The last runs 20 tests, including a check of all 120 orderings of the sample.

| What the script sees | Calculation | USD |
| --- | --- | ---: |
| All five rows | 12 + 3 + 3 + 5 − 3 | 20.00 |
| Repeated credit | Remove the second P-042 | −3.00 |
| Net result | 12 + 3 + 5 − 3 | 17.00 |

A different way to check the result is to sum the three distinct credits and subtract the one partial refund. The refund R-044 applies to P-043. P-042 and R-044 have the same amount but different IDs, so both count.

## Want to check a different export?

[Request a small offline tool](https://cholab.kr/make/en/) or [describe it in Korean](https://cholab.kr/make/). For example, you could ask for a CSV importer that keeps leading zeroes, flags duplicate IDs and saves rejected rows. Give one made-up input and its expected output. Custom tools cost 1–5 USDC. Work begins after quote acceptance and confirmation of payment or funded escrow.

## Decide whether the rule fits

Use one complete export from one account. Include the original credits for all refunds, even if the credit is dated before the refund report. The order of the rows does not matter. Each ID must represent one immutable event. A second snapshot of the same balance, a pending event and a correction to an earlier entry all require different rules.

Use UTF-8 CSV with a header or a JSON array of objects. Use exactly these five fields in any order. JSON values must all be strings. The limits are 10,000 records and 2 MiB.

| Field | Rule |
| --- | --- |
| `entry_id` | Unique event ID, 1–64 characters. Start with a letter or digit. ASCII letters, digits, dot, underscore, colon and hyphen are allowed. Case matters. |
| `kind` | `credit` adds to the total. `refund` reduces it. |
| `currency` | `USD` for every row. |
| `amount` | Positive decimal, up to 12 whole digits and two decimal places. Use `3.00`, even for a refund. Do not add a currency sign, thousands separator or minus sign. |
| `original_id` | Empty string for a credit. For a refund, the entry ID of the credit it reduces. |

Amounts are compared as whole cents. For the same ID, `3`, `3.0` and `3.00` count as the same amount. Repeated refunds are counted once. Refunds against any one credit cannot exceed that credit.

## Read a failed check

```sh
python3 reconcile.py examples/conflict.json
```

This command should stop with exit code 2 and no total. Records 2 and 3 share an ID but give two different amounts. Check the original source. Choosing the last row automatically could conceal an error. Record numbers start at one, excluding the header.

The script writes a JSON report to standard output on success and a diagnostic to standard error on failure. It does not change the input. Keep real exports local. Use synthetic rows when asking for help.

MIT license. [More examples and custom work](https://cholab.kr/work/en/).
