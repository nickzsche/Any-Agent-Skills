---
name: pareto-top-contributors
description: Use when you have name/value pairs and need to know which few items drive most of the total.
---

# Pareto Top Contributors

Ranks items by value and marks the smallest set that reaches a cumulative
share threshold (80 % by default). Pure arithmetic — it does not decide whether
the top items are worth acting on.

## When to use

- Finding which customers, SKUs, error codes or pages account for most revenue,
  cost, errors or traffic.
- Choosing what to fix first when a list is too long to attack at once.

## Inputs

- `--pairs name:value,...` inline, or `--csv file.csv` with two columns
  (name, value). Values must be ≥ 0.
- `--threshold` cumulative percent (default 80).
- Optional `--json`.

## Steps

1. Aggregate your data to one row per item with a single value column
   (revenue, count, minutes lost...).
2. Run `python3 scripts/pareto.py`.
3. Act on the starred "vital few" rows; ignore the rest until they are done.
4. If the vital few is more than ~20 % of the items, the distribution is flat
   and a Pareto cut is not meaningful — look for a different grouping.

## Expected output

Total, the count and share of the vital few, and a ranked table with share
and cumulative percent (starred rows are the vital few).

## Worked example

```bash
$ python3 scripts/pareto.py --pairs "checkout:50,search:30,cart:10,home:5,other:5"
total              100
items              5
vital few          2 of 5 items make 80.0 %
item                           value    share      cum
checkout                          50    50.0%    50.0% *
search                            30    30.0%    80.0% *
cart                              10    10.0%    90.0%
home                               5     5.0%    95.0%
other                              5     5.0%   100.0%
```

Two of five pages cause 80 % of the errors — fix those first.

## Failure cases

- **Mixed units** (revenue and count in one column) produce a meaningless total.
- **One item is 95 %**: the cut is trivially that item; the skill adds nothing.

## Verify

`python3 scripts/pareto.py --self-test` prints `self-test ok`.
