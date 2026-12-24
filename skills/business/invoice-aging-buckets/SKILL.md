---
name: invoice-aging-buckets
description: Use when an accounts-receivable export needs aging buckets (current, 1-30, 31-60, 61-90, 90+), overdue totals and top debtors as of a date.
---

# Invoice Aging Buckets

Standard AR aging: put every unpaid invoice into a bucket by days past due, sum the
outstanding amount per bucket, and rank customers. This computes it from a CSV of
invoices with due dates and optional partial payments.

## When to use

- Month-end AR aging for a small business or freelance ledger.
- Checking who owes the most and how old the debt is before a collection call.
- Comparing two as-of dates to see whether overdue balances are growing.
- Verifying an accounting system's aging report against raw invoice data.
- Preparing the receivables note for a bank or investor pack.

Not for: double-entry bookkeeping, VAT/tax treatment, credit notes/refunds, or
multi-currency conversion — amounts are summed as given.

## Inputs

- CSV with columns: `invoice_no`, `customer`, `due_date` (YYYY-MM-DD), `amount`,
  and optional `paid_amount` (defaults to 0).
- `--as-of YYYY-MM-DD` — the aging date (default: today).
- `--top N` — number of debtors to list (default 5).

## Steps

1. **Prepare the CSV**: one row per invoice, dates as ISO `YYYY-MM-DD`, numbers without
   currency symbols or thousands separators.
2. **Run the report**:

   ```bash
   python3 scripts/invoice_aging.py invoices.csv --as-of 2026-03-31
   ```

3. **Read the buckets**:
   - `current` — not yet due (days ≤ 0). Negative `oldest` days means the earliest due
     date is still in the future.
   - `1-30`, `31-60`, `61-90`, `90+` — days past due as of `--as-of`.
   - Fully paid invoices (`amount − paid_amount ≤ 0`) are excluded.
   - `Total outstanding` is all unpaid money; `overdue` excludes `current`.
4. **Follow up**: work the `90+` bucket first; the `Top debtors` line lists net
   outstanding per customer across all buckets.
5. **Re-run with a later `--as-of`** to confirm movement (invoices should roll forward
   one bucket per 30 days). Run at month end and keep the output with the ledger.

## Expected output

```
Receivables aging as of 2026-03-31
 current  count=1   outstanding=    1,200.00  oldest -10d
    1-30  count=1   outstanding=      500.00  oldest 11d
   31-60  count=1   outstanding=    2,400.00  oldest 44d
   61-90  count=0   outstanding=        0.00  -
     90+  count=1   outstanding=      300.00  oldest 136d
Total outstanding: 4,400.00  (overdue: 3,200.00)
Top debtors: Aster Metal 3,600.00, Bora Textile 500.00, Dora Foods 300.00
```

Exit status: 0 on success, 2 on missing file, bad dates or bad amounts (the row number
is included in the error).

## Worked example

`examples/invoices.csv` has six invoices as of 2026-03-31; INV-104 (500) is fully paid
and dropped, INV-102 (800, 300 paid) leaves 500 outstanding:

```bash
$ python3 scripts/invoice_aging.py examples/invoices.csv --as-of 2026-03-31
Receivables aging as of 2026-03-31
 current  count=1   outstanding=    1,200.00  oldest -10d
    1-30  count=1   outstanding=      500.00  oldest 11d
   31-60  count=1   outstanding=    2,400.00  oldest 44d
   61-90  count=0   outstanding=        0.00  -
     90+  count=1   outstanding=      300.00  oldest 136d
Total outstanding: 4,400.00  (overdue: 3,200.00)
Top debtors: Aster Metal 3,600.00, Bora Textile 500.00, Dora Foods 300.00
```

INV-101 is due 2026-04-10, so it sits in `current` with -10 days; INV-105 (due
2025-11-15) is 136 days overdue and lands in `90+`.

## Failure cases

- **Paid invoices** with `paid_amount >= amount` are silently excluded; if total looks
  low, check that the `paid_amount` column exists and is numeric.
- **Missing `paid_amount` column** is treated as all zero — every invoice shows as
  fully outstanding.
- **Overpayments** (negative outstanding) are excluded too, so they do not net against
  other invoices for the same customer.
- **Invalid dates or amounts** exit 2 with the CSV row number; fix the source row.
- **Timezone/holiday rules** are ignored: aging is calendar days, not business days.
- **Multiple currencies** are summed as raw numbers; filter by currency first.
- **Credit notes / negative amounts** produce no bucket entry (outstanding ≤ 0), so
  they will not offset positive invoices here.

## Verify

```bash
python3 scripts/invoice_aging.py --self-test
```

Asserts bucket boundaries (0 / 1 / 90 / 91 days), per-bucket counts, amounts and oldest
days, total and overdue totals, debtor ranking, rendered output, and that a bad date
raises.
