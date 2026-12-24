---
name: sql-index-candidate
description: Use when a WHERE-filtered query is slow and you need to decide whether an index would help.
---

# SQL Index Candidate

Estimates the rows a B-tree index on the query's equality columns would touch
and says whether it is worth adding. It is a planning aid, not a planner: it
ignores range predicates, joins, ordering and write-heavy tables.

## When to use

- A `WHERE a = ? AND b = ?` query is slow and you want a go/no-go before
  touching the schema.
- Reviewing a proposed index and the table's filter selectivity.

Not for: range scans (`BETWEEN`, `>`), `LIKE '%x'`, ORDER BY / GROUP BY
covering indexes, or partial indexes — read the actual `EXPLAIN` for those.

## Inputs

- `--rows` approximate table row count.
- `--col NAME:SEL` one per equality column; SEL is the fraction of rows that
  match a typical value (e.g. `status:0.02` = 2 % of rows per status).
  Get it with `SELECT count(*)/sum(count(*)) FROM t GROUP BY col` or an
  `EXPLAIN` estimate. Repeat the flag for each column.
- Optional `--json`.

## Steps

1. Run the query with `EXPLAIN` to confirm it is a sequential scan.
2. Measure selectivity per filtered column.
3. Run `python3 scripts/index_candidate.py --rows N --col ...`.
4. If the verdict is `index`, create the composite index with the most
   selective column first, then re-run `EXPLAIN`.
5. If the verdict is `skip`, the filter is too broad or the table too small —
   look at the query shape instead.

## Expected output

Estimated rows touched, the fraction of the table, the scan speedup and a
verdict (`index` or `skip: reason`).

## Worked example

```bash
$ python3 scripts/index_candidate.py --rows 1000000 --col status:0.02 --col customer_id:0.001
rows               1,000,000
index on           (customer_id, status)
rows touched       ~20  (0.0% of table)
est. speedup       50,000x
index
```

A million-row orders table filtered by customer and status touches ~20 rows
with a composite index — worth creating. The same `status` column alone
(40 % of rows per value) would be skipped.

## Failure cases

- **Stale statistics**: the planner ignores a good index when the table's
  stats are missing — run `ANALYZE` first.
- **Write-heavy table**: every index slows inserts; the verdict ignores that,
  so skip indexes on hot ingest tables unless reads dominate.

## Verify

`python3 scripts/index_candidate.py --self-test` prints `self-test ok`.
