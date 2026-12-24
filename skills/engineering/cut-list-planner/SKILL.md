---
name: cut-list-planner
description: Use when a build or woodworking job needs a cut list laid out across fixed-length stock. Packs parts greedily, accounts for saw kerf, and reports boards used and waste.
---

# Cut List Planner

A cut list that ignores kerf comes up short on the last piece. This packs part lengths
onto fixed-length stock with first-fit-decreasing, subtracts kerf between cuts, and
prints the per-board layout and total waste before you buy material.

## When to use

- Planning boards, pipes, extrusions or rails from fixed-length stock.
- Checking whether adding kerf changes the number of stock lengths needed.
- Comparing a parts list against what is in the garage before ordering.
- Any shelf, frame, workbench, fence or rack build with repeated lengths.

Not for: 2D sheet cutting (plywood panels need a nesting layout, not 1D bin packing),
cost optimization across mixed stock lengths, or angle/miter constraints.

## Inputs

- CSV with columns `part,length,qty` (length and stock in the same unit).
- Stock length (`--stock`), kerf width (`--kerf`, default 3), unit label (`--unit`).
- Stock is assumed uniform length; each board's used length includes `kerf × (pieces − 1)`.

## Steps

1. **Write the parts CSV** with one row per distinct part length:

   ```csv
   part,length,qty
   side,1200,2
   shelf,800,3
   rail,420,4
   ```

2. **Run the planner** with your stock length and blade kerf:

   ```bash
   python3 scripts/cut_list.py examples/parts.csv --stock 2440 --kerf 3
   ```

3. **Read each stock line** — pieces are listed longest first. Check the waste column:
   waste under ~10% is good for hand framing; higher means reordering or buying a
   shorter stock may help.
4. **Sanity-check the big pieces first.** A part longer than `--stock` exits 2 with an
   error; fix the design or the stock length.
5. **Cut in the listed order** (longest first per board) to keep offcuts useful, and
   mark each board number on the piece.
6. **Re-run with `--kerf 0`** only for a theoretical comparison; for real cutting keep
   the actual blade width.

## Expected output

```
stock 1: 1200, 1200  (used 2403, waste 37 mm)
stock 2: 800, 800, 800  (used 2406, waste 34 mm)
stock 3: 420, 420, 420, 420  (used 1689, waste 751 mm)
9 pieces from 3 x 2440 mm stock; total waste 822 mm (11.2%)
```

## Worked example

`examples/parts.csv` has 2 × 1200, 3 × 800 and 4 × 420 mm. With 3 mm kerf:

```bash
$ python3 scripts/cut_list.py examples/parts.csv --stock 2440 --kerf 3
stock 1: 1200, 1200  (used 2403, waste 37 mm)
stock 2: 800, 800, 800  (used 2406, waste 34 mm)
stock 3: 420, 420, 420, 420  (used 1689, waste 751 mm)
9 pieces from 3 x 2440 mm stock; total waste 822 mm (11.2%)
```

Three boards. The 751 mm offcut on board 3 is usable stock for a future small part —
write it on the sheet.

## Failure cases

- **Greedy packing is not optimal.** First-fit-decreasing can use one board more than a
  perfect packing; for expensive material try swapping the shortest and longest qty
  rows by hand and compare totals.
- **Kerf is charged between pieces only**, not for end trimming. If your first/last cuts
  also trim the board, add one kerf to the stock requirement per board (use `--kerf 0`
  and add 3–6 mm manually when near the limit).
- **Part longer than stock** exits 2; split the part into a joint or choose longer stock.
- **Mixed stock lengths** are not supported; run the planner once per stock length.
- **Grain/direction constraints** are ignored; if parts must run along grain, keep the
  layout but verify orientation before cutting.

## Verify

```bash
python3 scripts/cut_list.py --self-test
```

Asserts CSV parsing, piece counts, that two 1200 mm parts fit one 2440 board at kerf 0
and kerf 5, that 2 × 1220 with kerf 5 need two boards (1220 + 5 + 1220 > 2440), and
that an oversize part raises an error.
