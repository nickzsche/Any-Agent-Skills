---
name: csv-column-profile
description: Use when an unfamiliar CSV needs profiling before import: per-column types, null rates, distinct counts, ranges and top values.
---

# CSV Column Profile

Before writing a schema or loader, you want to know what is actually in each column:
is `id` an integer or a string with leading zeros, how many `amount`s are blank, does
`date` parse as ISO, does `city` have 2 values or 200. This profiles every column from
a CSV file with stdlib only and prints a one-line summary per column.

## When to use

- First look at a vendor export, survey dump or database CSV before loading it.
- Checking null rates and value ranges for a data-quality note.
- Deciding column types for `CREATE TABLE` or a Parquet schema.
- Spotting constant columns and accidental junk columns (e.g. `Unnamed: 7`).
- Detecting a column that looks numeric but has one text value hiding in it.

Not for: full statistical profiling (quantiles, histograms), cross-column
relationships, duplicate-row detection or fixing dirty data.

## Inputs

- A CSV with a header row (UTF-8, optional BOM).
- Optional `--top N` — number of most frequent values to show (default 3).
- Optional `--json` for machine-readable output.

## Steps

1. **Run the profiler**:

   ```bash
   python3 scripts/csv_column_profile.py orders.csv
   ```

2. **Read each column line**:
   - `type` — `integer`, `float`, `date` (YYYY-MM-DD), `bool` (true/false/yes/no/1/0),
     `text` or `empty`; inferred from the non-empty values only.
   - `nulls=N (P%)` — empty cells; a high percentage is a design decision to confirm.
   - `distinct` — unique non-empty values; `distinct=1` is a constant column, and
     `distinct == row count` suggests an identifier.
   - `min/max/mean` — for numeric and date columns; lexical min/max for text.
   - `top=[...]` — the most common values with counts.
3. **Check the type boundaries**: one stray text value turns a numeric column into
   `text`. Look at `top` for the offending value and clean it at the source.
4. **Write the schema**: integer → BIGINT/INT, float → DECIMAL/DOUBLE, date → DATE,
   bool → BOOLEAN, text → VARCHAR/TEXT. Confirm nullability from the null rate.
5. **Profile again after cleaning** — types should be stable and nulls intentional.

## Expected output

```
4 row(s), 5 column(s)
id: integer nulls=0 (0%) distinct=4 min=1 max=4 mean=2.50 top=['1' x1, '2' x1, '3' x1]
city: text nulls=1 (25%) distinct=2 min=Ankara max=Istanbul top=['Istanbul' x2, 'Ankara' x1]
amount: float nulls=1 (25%) distinct=3 min=7.25 max=30 mean=16.58 top=['12.5' x1, '30' x1, '7.25' x1]
paid: bool nulls=0 (0%) distinct=2 top=['true' x3, 'false' x1]
date: date nulls=0 (0%) distinct=3 min=2026-01-05 max=2026-02-01 top=['2026-01-05' x2, '2026-02-01' x1, '2026-01-20' x1]
```

Exit status: 0 on success, 2 on unreadable files or a CSV with no data rows.

## Worked example

`examples/orders.csv` has 4 rows with a blank `amount`, a blank `city` and mixed-case
`paid` values:

```bash
$ python3 scripts/csv_column_profile.py examples/orders.csv
4 row(s), 5 column(s)
id: integer nulls=0 (0%) distinct=4 min=1 max=4 mean=2.50 top=['1' x1, '2' x1, '3' x1]
city: text nulls=1 (25%) distinct=2 min=Ankara max=Istanbul top=['Istanbul' x2, 'Ankara' x1]
amount: float nulls=1 (25%) distinct=3 min=7.25 max=30 mean=16.58 top=['12.5' x1, '30' x1, '7.25' x1]
paid: bool nulls=0 (0%) distinct=2 top=['true' x3, 'false' x1]
date: date nulls=0 (0%) distinct=3 min=2026-01-05 max=2026-02-01 top=['2026-01-05' x2, '2026-02-01' x1, '2026-01-20' x1]
```

So `amount` is a nullable float (mean 16.58 over the 3 present values), `id` is a
unique integer, and `amount` should be loaded as nullable DECIMAL in the schema.

## Failure cases

- **Leading zeros** (`007`) fail the integer regex check and classify as `text` — correct
  for ZIP codes, but convert if you expected a number.
- **Mixed types** (99 numeric rows + one `"N/A"`) classify as `text`; `top` shows the
  outlier, and `min`/`max` become lexical.
- **Dates in other formats** (`01/02/2026`, `2026-1-5`) fall back to `text`; normalize
  first if the column should be a date.
- **Numbers with commas/currency** (`1,234.50`, `$10`) are `text` until cleaned.
- **`distinct == rows`** is inferred only from the counts; empty values are excluded so
  a column with 50% nulls can still show `distinct == non-null rows`.
- **Delimiter/encoding** must be standard comma UTF-8; semicolon or cp1252 files give a
  single `text` column — convert before profiling.
- **Very large files** are read fully into memory; sample first if it is gigabytes.

## Verify

```bash
python3 scripts/csv_column_profile.py --self-test
```

Asserts each type inference (integer, float, text, bool, date, all-empty), null counts
and percentages, distinct counts, min/max/mean arithmetic, top-value ordering, empty
input behavior, rendering and JSON serializability.
