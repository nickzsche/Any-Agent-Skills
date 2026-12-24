---
name: restaurant-bill-split
description: Use when a group dinner bill lists items and who shared each one and you need a fair per-person total with tip and tax.
---

# Restaurant Bill Split

Splits an itemised bill per person: each item's price is divided among the
diners listed for it, then tip and tax (percent of the subtotal) are added
proportionally to everyone's share. It handles one bill; it does not track
balances across nights or settle payments.

## When to use

- Five friends, three shared dishes and two personal drinks — who owes what?
- A team lunch where tip and tax must be included fairly.
- Settling up after a holiday where each couple paid for different items.

Not for: splitting by equal shares regardless of what was eaten (divide the
total by the head count in your head), or debts across multiple events.

## Inputs

CSV with columns `item,price,diners`. `diners` is space- or `+`-separated
names. `--tip` and `--tax` are percentages of the food subtotal (default 0).
`--json` for machine output.

## Steps

1. Transcribe the receipt: one row per item, price, and who had it.
2. Add tip and tax as percentages if they are not already in the prices.
3. Run `python3 scripts/bill_split.py dinner.csv --tip 10`.
4. Read each person's line; round up to the currency's smallest unit when
   collecting.

## Expected output

Subtotal, tip, tax and total line, then each person's amount, largest first.

## Worked example

`examples/dinner.csv` (Pizza 30 shared by alice+bob, Wine 20 carol, Beer 8
alice), 10 % tip:

```bash
$ python3 scripts/bill_split.py examples/dinner.csv --tip 10
Subtotal 58.00 + tip 10% + tax 0% = 63.80
  alice       25.30
  carol       22.00
  bob         16.50
```

Alice's share is 15 (half pizza) + 8 (beer) = 23 before tip, ×1.1 = 25.30.

## Failure cases

- **Missing columns or empty rows** exit 2.
- **Item with no diners** exits 2 naming the item.
- **Negative price** (a refund) exits 2; add refunds as a separate settlement.
- **Tip on tax / tax on tip**: the model charges both on the food subtotal;
   if your locality taxes the tip, add it to `--tax` instead.
- **Rounding drift**: per-person values are rounded to 0.01, so their sum can
   differ from the total by a cent or two.

## Verify

```bash
python3 scripts/bill_split.py --self-test
```

The self-test checks the worked example without tip and with 10 % tip.
