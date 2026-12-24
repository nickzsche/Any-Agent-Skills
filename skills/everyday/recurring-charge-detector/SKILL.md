---
name: recurring-charge-detector
description: Use when a bank or card statement export needs to become a list of subscriptions, and you want the ones you forgot plus any price creep or double charges. Groups transactions by merchant, detects periodic billing, and totals the monthly burn.
---

# Recurring Charge Detector

Statements do not label subscriptions — they label transactions. This skill groups them by
merchant, measures the spacing between charges, and reports what is actually recurring, what
each one costs per month, and where the price went up or a charge landed twice.

## When to use

- "What am I subscribed to and what does it cost me per month?"
- Auditing spend before a renewal, a budget review or a company card cleanup.
- Checking whether a service quietly raised its price or billed twice in one cycle.
- Importing a CSV from a bank, card or payment provider (Stripe/İyzico payouts, etc.).

Not for: categorising every purchase (this only reports periodic ones), detecting fraud, or
"cancelling" anything — it never acts on an account.

## Inputs

- A CSV of transactions with a date, a description and an amount column.
- Column names are auto-detected from common labels (`date`/`tarih`, `description`/`merchant`/
  `açıklama`, `amount`/`tutar`); force them with `--date-col`, `--desc-col`, `--amount-col`.
- Optional: `--currency TRY` for display, `--min-amount 1` to ignore noise, `--json`.

## Steps

1. Run against the export:

   ```bash
   python3 scripts/recurring.py statement.csv
   ```

2. Read the report top-down (monthly cost descending). Each line gives merchant, typical
   amount, detected cycle, occurrence count, and the last date seen.
3. Act on the flags, in this order:
   - `PRICE↑` / `PRICE↓` — the amount changed from the previous charge; check whether the
     change was announced and whether it is worth keeping.
   - `DUP` — same merchant and same amount within a few days: a duplicate charge to dispute.
   - `IRREGULAR` — spaced too unevenly for a clean cycle; inspect manually (usage-based
     billing, annual plans caught mid-cycle, or a merchant you actually use a lot).
4. Total the monthly column and compare with the previous month's report if you keep one.

## Expected output

```
merchant                  amount  cycle       n  last          monthly  flags
GYM MEMBERSHIP            450.00  monthly     2  2025-07-01     450.00  STALE last 2025-07-01
NETFLIX                   149.99  monthly     6  2025-11-18     149.99
SPOTIFY                    59.99  monthly     5  2025-11-05      59.99  PRICE↑ +10.00
RANDOM SHOP                 89.90  -           1  2025-11-22          -
------------------------------------------------------------
detected: 3 recurring, est. monthly total 659.98 TRY
```

Exit code 0 always (a report is not an error); 2 on unreadable input.

## Worked example

`examples/statement.csv` is a six-month synthetic statement with Netflix (monthly, steady),
Spotify (monthly, then +10), a gym that stopped in July, and a one-off shop:

```bash
$ python3 scripts/recurring.py examples/statement.csv --currency TRY
merchant                  amount  cycle       n  last          monthly  flags
GYM MEMBERSHIP            450.00  monthly     2  2025-07-01     450.00  STALE last 2025-07-01
NETFLIX                   149.99  monthly     6  2025-11-18     149.99
SPOTIFY                    59.99  monthly     5  2025-11-05      59.99  PRICE↑ +10.00
RANDOM SHOP                89.90  -           1  2025-11-22          -
------------------------------------------------------------
detected: 3 recurring, est. monthly total 659.98 TRY
```

The subtlety worth noticing: the gym is *detected* as recurring but flagged stale, so the
headline total should be read as "burn including things you may have forgotten" — which is
exactly why the report exists.

## Failure cases

- **Annual or quarterly plans** show a 350–380 day gap and two occurrences at most; the
  detector reports them as `yearly`/`quarterly` only when there are at least 2 charges
  spanning the interval. A single charge of a yearly subscription looks like a one-off.
- **Renamed merchants** ("AMZN MKTP" vs "Amazon") split into separate merchants. Normalisation
  strips digits and punctuation but does not know brand aliases — merge by editing the CSV or
  accept the split and read both lines.
- **Refunds/negative amounts** are skipped from cycle detection but kept in the printout, so a
  fully refunded subscription may still appear; check the sign column before acting.
- **Multiple charges per month** (weekly billing, usage-based) will not match the monthly
  window and are flagged `IRREGULAR` rather than silently mislabelled.
- Date format ambiguity (01/02/2025): the parser tries ISO → D/M/Y → M/D/Y and warns which
  it chose; verify on one row before trusting intervals.

## Verify

```bash
python3 scripts/recurring.py --self-test
```

Asserts: a synthetic monthly series is detected as monthly with the right monthly cost;
a price change is flagged; a single charge is not reported as recurring; a duplicate within
three days gets `DUP`; and column auto-detection works in English and Turkish headers.
