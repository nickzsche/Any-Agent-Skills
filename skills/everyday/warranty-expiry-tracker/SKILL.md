---
name: warranty-expiry-tracker
description: Use when purchase records need warranty expiry dates and a list of items whose cover ends soon. Computes expiry as purchase date plus months (month-end safe) and lists expiring, expiring today and expired items by date.
---

# Warranty Expiry Tracker

Warranties are forgotten until the receipt is gone. This reads a purchases CSV, adds
the warranty months to each purchase date (clamping to month-end for dates like
Jan 31 + 1 month), and lists everything expiring within N days of a reference date,
with days left and cost.

## When to use

- Tracking appliances, electronics and tools for a household or small office.
- Deciding which items to claim before warranty ends.
- Digitizing receipts into a simple reminder list.
- Checking a batch of purchases for lapsed coverage.

Not for: manufacturer registration portals, RMA/return windows (usually days from
delivery), insurance policies, or legal claims. Date arithmetic is calendar-month
based, not day-count based.

## Inputs

- CSV with columns `item,purchased,months[,cost]`:
  - `purchased`: `YYYY-MM-DD`
  - `months`: integer warranty length in months (> 0)
  - `cost`: optional purchase cost (number, no currency symbol)
- `--today YYYY-MM-DD` (defaults to today) and `--within N` days (default 60).

## Steps

1. **Build the CSV**, one row per purchased item. Round partial coverage up to whole
   months (e.g. 2 years = 24) and note extended warranties separately.
2. **Run the tracker**:

   ```bash
   python3 scripts/warranty_expiry.py purchases.csv --within 60 --today 2027-01-01
   ```

3. **Read the output sorted by expiry**: expired items show days ago, today shows
   "expires today", future shows days left. Items outside the window are omitted.
4. **Act on the window**: claim anything "expires today"/few days left with the
   receipt and photo; put upcoming ones (30–60 days) into a reminder list.
5. **Re-run monthly** with a fresh `--today` to get the next window; keep the CSV in
   sync when new purchases happen.
6. **Keep receipts** referenced by item name (e.g. `item` = "laptop (receipt 2026-06)").

## Expected output

```
Warranties expiring by 2027-03-02 (today 2027-01-01):
  2027-01-01  kettle  (expires today)  cost 40.00
1 warranties in window
```

## Worked example

`examples/purchases.csv` has a laptop bought 2026-06-01 (24 months → 2028-06-01), a
kettle bought 2026-01-01 (12 months → 2027-01-01) and a phone bought 2026-12-01
(12 months → 2027-12-01). Checking within 60 days of 2027-01-01:

```bash
$ python3 scripts/warranty_expiry.py examples/purchases.csv --within 60 --today 2027-01-01
Warranties expiring by 2027-03-02 (today 2027-01-01):
  2027-01-01  kettle  (expires today)  cost 40.00
1 warranties in window
```

Only the kettle is in the 60-day window and it expires today — claim it now. With
`--within 600` the phone (334 days) and laptop (517 days) would also appear, sorted by
date.

## Failure cases

- **Warranty measured in days/years** (90 days, 2 years): convert to months (91 days
  ≈ 3 months; 2 years = 24 months) or edit the script for day-based expiry. Calendar
  month addition is not the same as 30-day blocks.
- **Month-end clamping**: Jan 31 + 1 month = Feb 28/29, not Mar 2/3. This matches most
  warranty terms ("same day next month, or last day of that month").
- **No receipt / unknown purchase date**: the tracker cannot invent it; leave the item
  out until you find the date.
- **Extended warranties added later**: add months to the row and note the extension in
  the item name; the script has one warranty length per row.
- **Renewed/rolled-over coverage**: create a second row with the renewal date and
  months, or update the first row.
- **Missing/bad dates or months ≤ 0** exit 2 with the line number.
- **Currency**: cost is printed as a bare number; format it in the sheet/exports.

## Verify

```bash
python3 scripts/warranty_expiry.py --self-test
```

Asserts month-end clamping (Jan 31 + 1 → Feb 28; Dec 31 2027 + 14 → Feb 28 2029),
window filtering at 60 vs 600 days, sorting by expiry, "expires today" and "expired"
wording, and the empty-window message.
