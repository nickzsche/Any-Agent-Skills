---
name: sql-join-cardinality
description: Use when you are about to join two tables and want an estimate of the resulting row count and fan-out before running the query.
---

# SQL Join Cardinality

From the row count and distinct-key count of each table, estimates how many rows an inner join
will produce and how many right-table rows each left key matches on average. Catches fan-out
joins and missing join conditions before they hit a production database.

## When to use

- Sizing an export or a materialised view before building it.
- Explaining why a report has more rows than the source table.
- Reviewing a join in a pull request without access to the live data.

Not for: exact counts (run the query with `COUNT(*)`), skewed keys (the estimate assumes
uniform distribution), or optimizer decisions.

## Inputs

- `--left`: `name:rows:key_column:distinct_keys` for the left table.
- `--right`: same format for the right table.
- `--shared`: optional fraction of left keys that exist in the right table, 0 to 1, default 1.

## Steps

1. **Gather** `COUNT(*)` and `COUNT(DISTINCT key)` for both tables.
2. **Run**:

   ```bash
   python3 scripts/join_cardinality.py --left "orders:1000:customer_id:900" --right "customers:900:id:900"
   ```

3. **Read** the estimate and any warning; a fan-out above 2 duplicates left rows.

## Expected output

```
Estimated inner join rows: 1000
Matched keys: 900
Rows per matched key (fan-out): 1.11
```

Exit status: 0 on success, 2 on bad input.

## Worked example

```bash
$ python3 scripts/join_cardinality.py --left "orders:1000:customer_id:900" --right "customers:900:id:900"
Estimated inner join rows: 1000
Matched keys: 900
Rows per matched key (fan-out): 1.11
$ echo $?
0
```

A many-to-many join fans out: 100 posts and 100 tags sharing 10 keys produce 1000 rows and a
fan-out of 100, with a warning printed.

## Failure cases

- **Skewed keys**: one customer with half the orders makes the uniform estimate too low; the
  real count is larger when the big key also matches many right rows.
- **Missing join condition**: a cross join is not modelled; if the output is more than 3x the
  left table a warning suggests checking the `ON` clause.
- **Distinct greater than rows**: `x:5:k:9` → exit 2.
- **No shared keys**: `--shared 0` gives zero rows and no warning.

## Verify

```bash
python3 scripts/join_cardinality.py --self-test
```

Asserts the one-to-many estimate, a many-to-many fan-out, the half-shared case, an empty table,
and rejection of malformed specs.
