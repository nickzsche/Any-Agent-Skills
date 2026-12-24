---
name: pivot-table-text
description: Use when a long CSV of category, category, value rows needs to become a cross-tab (one row per group, one column per sub-group) as text or JSON.
---

# Pivot Table Text

Pivots a CSV with three key columns into a cross-tabulation: unique values of
`--rows` become rows, unique values of `--cols` become columns, and `--value`
is aggregated per cell with sum, mean, min, max or count. It builds small
cross-tabs without a spreadsheet; it does not do multi-key pivots, filtering
or totals.

## When to use

- "Sales by region and quarter" or "bugs by severity and sprint" from a raw
  event list.
- Getting a quick matrix into a report or chat as plain text.
- Producing JSON cells for another script.

Not for: pivots with more than one row or column key (concatenate the keys
into a new column first), or weighted averages (do those in a spreadsheet).

## Inputs

CSV with a header. `--rows`, `--cols`, `--value` name columns. `--op` is one
of sum (default), mean, min, max, count. `--json` for a `{columns, rows}`
object. Missing cells print as `-`.

## Steps

1. Run `python3 scripts/pivot_table.py data.csv --rows region --cols quarter --value sales`.
2. Read the matrix; empty cells mean no records for that pair.
3. Switch `--op mean` when counts per cell differ and a sum would mislead.
4. Use `--json` when the output feeds another step.

## Expected output

A fixed-width table with the op and value column in the header, one line per
row key, `-` for empty cells.

## Worked example

`examples/sales.csv`:

```csv
region,quarter,sales
East,Q1,10
East,Q2,20
West,Q1,5
East,Q1,30
West,Q3,7
```

```bash
$ python3 scripts/pivot_table.py examples/sales.csv --rows region --cols quarter --value sales
                         Q1     Q2     Q3
East                     40     20      -
West                      5      -      7
```

East/Q1 has two records (10 and 30) summed to 40. With `--op mean` the same
cell is 20.

## Failure cases

- **Non-numeric value** in the value column (e.g. `n/a`) exits 2; clean or
  drop those rows first.
- **Missing column name** exits 2 with a `KeyError` naming the column — check
  spelling and whitespace in the header.
- **Uneven counts**: a sum favours cells with more records; use `mean` or
  `count` alongside.
- **Many distinct column values** (hundreds of IDs) produce an unreadable
  line; aggregate the column key first.

## Verify

```bash
python3 scripts/pivot_table.py --self-test
```

The self-test checks column ordering, summed cells, empty-cell handling and
the mean op on the example data.
