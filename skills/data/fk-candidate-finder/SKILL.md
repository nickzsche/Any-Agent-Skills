---
name: fk-candidate-finder
description: Use when two CSV exports have no declared relationship and you need the likely foreign-key column.
---

# FK Candidate Finder

Given a parent CSV with a key column and a child CSV with unknown columns,
reports which child column's values are contained in the parent key. Use it to
guess how two exports join before writing SQL or pandas merges. It does not
prove a relationship — a column that happens to hold the same codes is a
false positive.

## When to use

- A vendor sends `orders.csv` and `regions.csv`; you need the join column.
- An unfamiliar database export with column names like `ref_1`, `ref_2`.
- Checking that an ETL actually populated the FK column (match share should
  be 100 %, not 97 %).

Not for: composite keys, fuzzy matching (`"US "` vs `"US"`), or validating
that the parent key is itself unique (use `data/primary-key-candidate`).

## Inputs

- `--parent-csv` file with the key column.
- `--key` name of the key column in the parent file.
- `--child-csv` file whose columns are scored.
- `--json` for machine-readable output.

Both files need a header row; the first column set is read as strings.

## Steps

1. Identify the parent table and its key column (`id`, `code`, `sku`).
2. Run the script against the child export.
3. The best column is reported with its match share. Expect 100 % for a
   populated FK; 95–99 % means orphans and the join will drop rows.
4. Confirm by checking cardinality: a true FK column repeats parent keys
   (many orders → one region). A column that is unique per child row is not
   an FK even if it matches.
5. Write the join using the candidate, then count rows before and after to
   make sure the loss matches the orphan count.

## Expected output

The best-scoring child column and the share of its values found in the
parent key.

## Worked example

```bash
$ python3 scripts/fk_candidate.py --parent-csv examples/regions.csv --key id --child-csv examples/orders.csv
Likely FK column: region_id
  100.0% of its values appear in parent key 'id'
```

`orders.csv` has columns `oid`, `region_id`, `note`; only `region_id` is
fully contained in the region ids, so that is the join. `oid` values (501–506)
are not region ids and score 0 %; the free-text `note` column scores 0 % too.

## Failure cases

- **Free-text child column that happens to include key values** (`note` =
  `"1"`) scores 100 % too; the script picks the first best scorer. Confirm
  with cardinality before trusting it.
- **Key values formatted differently** (`001` vs `1`) score 0 %; normalise
  both sides first.
- **Empty child file** raises `no rows`; a parent without the `--key`
  column raises `no column '<key>'`.
- **Orphans**: a match share below 100 % is a data-quality finding, not a
  script error — report the orphan count.

## Verify

```bash
python3 scripts/fk_candidate.py --self-test
```

Builds a tiny parent/child pair in a temp dir and asserts the true FK
column scores 1.0 while an unrelated text column scores 0.0.
