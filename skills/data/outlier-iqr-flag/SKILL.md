---
name: outlier-iqr-flag
description: Use when a CSV has numeric columns and you need to find the rows whose values are suspiciously far from the rest before charting or averaging.
---

# Outlier IQR Flag

Flags outlier rows per numeric column using the IQR rule: a value is an
outlier when it falls outside `[Q1 - k·IQR, Q3 + k·IQR]` (quartiles by linear
interpolation, default k = 1.5). It finds candidates to inspect; it does not
say a value is wrong or delete anything.

## When to use

- Averaging a column and one absurd row (a typo'd 10000 instead of 100) is
  dragging the mean.
- Cleaning sensor, sales or survey exports before plotting.
- Deciding which rows to confirm with the data owner before a report.

Not for: columns that are legitimately heavy-tailed (income, response times)
where the IQR rule flags many real values — treat those as a distribution to
model, not as errors. Needs at least 4 rows per column for quartiles to mean
anything.

## Inputs

CSV with a header row. Every column whose non-empty values all parse as
numbers is analysed; text columns are skipped. `--k` sets the multiplier
(3.0 for a looser rule), `--json` for machine output. Line numbers count the
header as line 1.

## Steps

1. Export the table as CSV.
2. Run `python3 scripts/outlier_iqr.py data.csv`.
3. For each flagged line, check the source record: fix typos, otherwise keep
   the value.
4. Re-run after fixes until only values you have consciously kept remain.

## Expected output

One block per numeric column: bounds, count, and the flagged lines with their
values. `--json` returns a list of `{column, low, high, count, rows}`.

## Worked example

`examples/values.csv`:

```csv
id,v
a,1
b,2
c,3
d,4
e,100
```

```bash
$ python3 scripts/outlier_iqr.py examples/values.csv
v: bounds [-1.0, 7.0] -> 1 outlier(s)
  line 6: 100.0
```

Five values 1,2,3,4,100: Q1 = 2, Q3 = 4, IQR = 2, so the upper fence is
4 + 1.5·2 = 7 and the 100 on line 6 is flagged.

## Failure cases

- **Fewer than 4 rows**: quartiles still compute but the fences are too tight
   to be meaningful; widen `--k` or skip the column.
- **Column with a single distinct value**: IQR = 0, so every other value is an
   outlier — usually a sign the column is an ID, not a measure.
- **Mixed text in a numeric column** (e.g. `n/a`): the column is skipped
   entirely; clean the placeholders first.
- **Empty file** exits 2.
- **Legit tail values** are flagged along with errors — the rule knows nothing
   about the domain.

## Verify

```bash
python3 scripts/outlier_iqr.py --self-test
```

The self-test checks that 100 among 1–7 is flagged, 8 among 1–7 is not, and
the `id` text column is ignored.
