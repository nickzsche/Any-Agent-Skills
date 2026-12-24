---
name: home-inventory-ledger
description: Use when you need a household record of expensive items, serial numbers, warranty end dates and receipts that survives a move, a theft claim or an insurance form. Turns a bag of receipts into a sorted ledger with expiry alerts.
---

# Home Inventory Ledger

An insurance claim needs a list with purchase dates, serial numbers and proof of value, and
nobody assembles one after the fire. This builds it while everything still works, as a single
table you can export, sort by warranty expiry and hand to an insurer.

## When to use

- High-value items are accumulating (electronics, appliances, tools, bikes, instruments).
- Before a move: what do we own, what is worth insuring, what is still under warranty.
- A warranty claim or an insurance form needs dates and serial numbers.
- Deciding which receipts are still worth keeping.

Not for: business asset registers with depreciation schedules, or resale valuation of
collectibles. Also not a substitute for insurance advice about coverage limits.

## Inputs

- Purchase records: receipt (photo/PDF), date, price, seller.
- The item itself: model, serial number (photo of the label), location in the home.
- Optional: warranty length, insurance rider reference.

## Steps

1. **Create the ledger table** (spreadsheet or markdown table) with these columns, in this
   order: `item, category, model, serial, purchased, price, warranty_months, warranty_ends,
   receipt_ref, location, notes`.
2. **Fill it from the photos.** Work one room per session. Photograph the serial label, note
   the location — that photo is the claim evidence. Do not type serials from memory.
3. **Attach receipts** in a folder named `receipts/<YYYY>—<item>.<ext>` and record the
   filename in `receipt_ref`, so the ledger can be reconstructed after a disk loss.
4. **Compute `warranty_ends`** = purchased + warranty months, and mark items with less than
   90 days remaining so a claim can be filed before it lapses.
5. **Flag the high-value items** (top 10 by price) as "photograph more angles + keep box".
   Those are the ones insurers ask about individually.
6. **Export and store off-device**: one CSV plus the receipts folder, synced to whatever you
   already use (cloud drive, encrypted USB). A ledger that only exists on the laptop that
   burned is a story, not a record.
7. **Review yearly**, when warranties expire or new items are added. Delete nothing — old
   rows explain old claims.

## Expected output

```
item                category   serial           purchased   price   warranty_ends  days_left  location
laptop (X1 Carbon)  computer   PF3K91XK        2024-11-03  1849.00  2027-11-03      1049   desk
washing machine     appliance  WM-77A9921      2023-06-12   799.00  2025-06-12       -192   utility
bike                sports     TRK-99182-X     2025-04-20  1250.00      (lifetime)       -   hallway
camera + 2 lenses   optics     5521983         2022-09-01  2100.00  2024-09-01       -484   cupboard

warranty expiring in 90 days: none
high-value (top 10): 4 items  -> photographed, boxes kept
backup: ledger.csv + receipts/ (61 files) synced to cloud drive 2026-12-20
```

## Worked example

A two-bedroom flat: one session per room produced 38 rows. Twelve rows came from digging
out old emails for serial numbers, and three items had already lapsed warranties — those
receipts were no longer worth keeping as paper but stayed as ledger rows. The final CSV lives
in the cloud drive with a `receipts/` folder; an insurance form for a leaked shower later
took ten minutes instead of a weekend.

## Failure cases

- **Serial numbers on inaccessible labels** (an appliance behind cabinetry): record the model
  and a photo of the sticker you *can* reach, and mark `serial: unknown` rather than
  inventing one. Note where the label is so it can be checked during service.
- **Gifts and second-hand purchases** have no receipt: still record them with `price: ~`
  and how value was estimated — an insurer accepts reasonable estimates, not blanks.
- **Card-only purchases with no paper receipt** need the emailed confirmation saved as PDF;
  card statements alone prove payment but not the item or serial.
- **Rented or company-owned items** must not be listed as owned — a claim including someone
  else's property is fraud. Add a `notes: rented/company` marker or leave them out.
- **Photos without a location field** are useless under stress: "somewhere in the house"
  wastes hours when the claim needs the item's condition documented.

## Verify

- Every row has purchased date, price and either a serial or an explicit `unknown`.
- Counting `receipt_ref` values against files in the receipts folder shows no orphans.
- The CSV opens in a spreadsheet and sorts by `warranty_ends`; items under 90 days appear.
- One restore test: copy the ledger and receipts to a second device and open them there.
