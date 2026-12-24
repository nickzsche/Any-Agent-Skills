---
name: primary-key-candidate
description: Use when a CSV column must be checked for uniqueness and empties before it is used as a primary key or join key.
---

# Primary Key Candidate

Scans one CSV column and reports unique, empty and duplicate counts, then says
whether the column can serve as a primary key. It does not fix duplicates or
suggest composite keys — it only reports.

## When to use

- Loading a spreadsheet into a database and the `id` column is suspect.
- Joining two exports and rows are multiplying — check the join key first.
- Auditing a hand-maintained list for duplicate entries.

Not for: fuzzy near-duplicates ("Acme Ltd" vs "Acme Limited") or whitespace
variants — normalise before checking.

## Inputs

- CSV file path (header row required), or `-` for stdin.
- `--column` column name or 0-based index.
- Optional `--json`.

## Steps

1. Open the CSV and confirm the header row exists.
2. Run the script with the column name.
3. If `usable as primary key: no`, read the `empty` and `duplicates` counts.
4. Fix the data (fill empties, dedupe) and re-run until it prints `yes`.

## Expected output

One line with row, unique, empty and duplicate counts, then a yes/no verdict.

## Worked example

```bash
$ python3 scripts/pk_candidate.py examples/customers.csv --column id
4 rows | unique 2 | empty 1 | duplicates 1
usable as primary key: no
```

Four rows, but one is empty and one is a repeat: two distinct values. Not
usable until the empty row is filled and the duplicate is resolved.

## Failure cases

- **Column not found** exits with `column '<name>' not found`.
- **Empty file** exits with `empty file`.
- **Rows shorter than the header** are treated as empty for that column, which
  lowers the unique count — check the source export for truncated rows.
- **Case or whitespace variants** (`"A"` vs `"a "`) count as different values;
  normalise first if that matters.

## Verify

```bash
python3 scripts/pk_candidate.py --self-test
```

Checks a clean column, a column with one duplicate and one empty, an all-empty
column, and the usable/not-usable verdicts.
