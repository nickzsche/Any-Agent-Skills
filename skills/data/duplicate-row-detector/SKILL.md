---
name: duplicate-row-detector
description: Use when a CSV may contain repeated rows or the same key with conflicting values.
---

# Duplicate Row Detector

Finds two kinds of duplicates in a CSV: fully identical rows (after trimming
whitespace and collapsing inner spaces), and rows sharing a key column while
differing elsewhere. It reports line numbers only — it does not merge, delete,
or canonicalise rows.

## When to use

- Importing a CRM/contact export and suspecting repeated records.
- Debugging a join that multiplies rows because one side has duplicates.
- Checking a deduplicated file before loading it into a database.
- Finding the same customer under casing or whitespace variants.

Not for: fuzzy matching on names (typos, transpositions), record linkage
across files, or entity resolution. Keys must match after lowercase + whitespace
normalisation.

## Inputs

- CSV path with a header row.
- `--key` comma-separated key columns for near-duplicate grouping (e.g. `email`
  or `email,phone`); optional.
- Optional `--json`.

## Steps

1. Run without `--key` first to find exact duplicate rows.
2. Re-run with `--key email` (or the natural key) to find rows that agree on
   the key but differ in other columns — these are the ones needing a merge
   decision.
3. Exact duplicates print the first line number and the repeated ones; decide
   which to keep (usually any, if identical).
4. Near-duplicate groups list all line numbers; inspect the differing columns
   before deleting.
5. Use `--json` for a scripted cleanup; the result nests rows under
   `near_groups` keyed by the normalised key.

## Expected output

`rows` count, `exact groups` count with `line X repeated at [...]`, and when a
key is given, `near-dup groups` with normalised key → line list. Exit code 1
when any duplicate is found, 0 when clean.

## Worked example

```bash
$ python3 scripts/duplicate_rows.py examples/customers.csv --key email
Duplicate row scan: examples/customers.csv
rows              5
exact groups      1
  line 5 repeated at [6]
key               email
near-dup groups   2
  'ada@example.com' -> lines 2, 3
  'bob@example.com' -> lines 4, 5, 6
```

Lines 5 and 6 are byte-identical copies; lines 2-3 are the same email with
different id/casing/whitespace; lines 4-6 are the bob record repeated twice
(one exact pair plus the merged group).

## Failure cases

- **Whitespace/case only**: `norm()` trims and lowercases, so `" Ada@x.com "`
  equals `ada@x.com`; accents and unicode lookalikes are not folded.
- **Key column missing**: a nonexistent `--key` column normalises to empty for
  every row and is skipped, so near-duplicate detection silently returns
  nothing — check the header names.
- **Empty key groups** (rows with a blank key) are ignored by design.
- **Exact matching includes all columns**, so a differing `id` prevents a match;
  that is why the near-duplicate pass exists.
- **Line numbers are 1-based file lines**, header is line 1; quoting/embedded
  newlines in fields can shift line numbers from row numbers.

## Verify

```bash
python3 scripts/duplicate_rows.py --self-test
```

The self-test checks the 5-row fixture: one exact group (line 4 repeated at 5),
two near-duplicate groups with `a@x.com` starting at line 2, and that omitting
the key yields no near groups.
