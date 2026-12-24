---
name: pg-explain-triage
description: Use when a PostgreSQL query is slow and you have, or can get, its EXPLAIN ANALYZE output and need to know which plan node really costs the time and what to change.
---

# Postgres EXPLAIN Triage

Ranks the nodes of an `EXPLAIN (ANALYZE, FORMAT JSON)` plan by the time each one spends
itself, and turns the plan into a short list of findings. Reading the raw plan leads to the
wrong node for four reasons:

- **Time and rows are averages per loop.** `actual time=0.007 loops=10000` is 70 ms.
- **A node's time includes its children**, so the top nodes always look slowest.
- **Under `Gather`, loops overlap.** 40 ms with 3 loops is 40 ms of waiting, not 120.
- **Foreign key checks are not in the plan tree.** They are listed separately as triggers.

## When to use

- A query is slow and there is a plan to read.
- Comparing plans before and after an index, `ANALYZE` or a rewrite.
- A `DELETE` or `UPDATE` is slow although its plan looks trivial.

Not for: finding which query is slow (use `pg_stat_statements`), lock waits (the plan shows
elapsed time, not the reason for it), other databases, or a yes/no on one simple equality
index (`sql-index-candidate`).

## Inputs

- A file with the JSON plan of one statement, or `-` for stdin.
- `--top N` nodes to list (default 5), `--json` for machine output.

## Steps

1. Put `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` in front of the query and save the plan:

   ```bash
   psql -XqAt -f query.sql > plan.json
   ```

   `ANALYZE` executes the statement. Wrap a write in `BEGIN; ... ROLLBACK;`, and do not run
   it on production without agreement. Use the real parameter values, because the plan
   depends on them.
2. Run it two or three times and keep the last plan, so that a cold cache is not measured.
3. Run `python3 scripts/pg_explain.py plan.json`.
4. Work through the findings in this order:

   | Finding | Usual fix |
   | --- | --- |
   | `trigger ...` | Index the referencing column of the child table |
   | `rows underestimated` / `overestimated` | `ANALYZE`; if columns depend on each other, `CREATE STATISTICS`; rewrite `f(col) = x` |
   | `read N rows to keep M` | Index the filter columns, equality columns first |
   | `N loops of ...` | Fewer outer rows, a covering index, or a hash join once estimates are right |
   | `spilled` / `batches` / `lossy` | Raise `work_mem` for that session only, or sort fewer rows |
   | `heap fetches` | `VACUUM` the table |

   Fix estimates before adding indexes: a wrong estimate can make the planner ignore a good
   index.
5. Change one thing, save a new plan, and compare the `execution` lines and the top node.

## Expected output

Execution and planning time, then the top nodes with `SELF ms` (own time), `SHARE` of the
execution time, `TOTAL ms` (with children, all loops), loops, and planned and actual rows per
loop. The findings follow. Exit status 0 with a report, 2 on bad input.

## Worked example

All plans in `examples/` come from PostgreSQL 16 with the tables in `examples/schema.sql`
(200,000 orders, 1.2 million items). `examples/query.sql` sums revenue for refunded orders
from Ankara:

```bash
$ python3 scripts/pg_explain.py examples/before.json
execution 152.8 ms, planning 5.9 ms, 7 nodes
  SELF ms  SHARE  TOTAL ms   LOOPS   PLANNED    ACTUAL  NODE
     70.0    46%      70.0   10000         7         6  Index Scan using order_items_order_id on order_items i
     25.4    17%      25.4       1       141     10000  Seq Scan on orders o
     23.0    15%     128.7       1       846     59867  Sort
     22.2    15%     151.0       1       846      5001  Aggregate
     10.3     7%     105.7       1       846     59867  Nested Loop
findings: 3
  - Seq Scan on orders o: rows underestimated 71x (planned 141, got 10000 per loop); join choices above it rest on this
  - Seq Scan on orders o: read 200000 rows to keep 10000, no index covers ((city = 'Ankara'::text) AND (country = 'TR'::text) AND (status = 'refunded'::text))
  - Index Scan using order_items_order_id on order_items i: 10000 loops of 0.007 ms each; reduce the loops, the single step is fast
```

The slowest node prints about 0.007 ms in the raw plan, less than any other. The estimate is
wrong because every Ankara order in this data is also a refunded TR order, while the planner
multiplies the three probabilities as if they were independent. `examples/fix.sql` adds extended statistics and two
indexes:

```bash
$ python3 scripts/pg_explain.py examples/after.json
execution 70.5 ms, planning 2.2 ms, 6 nodes
  SELF ms  SHARE  TOTAL ms   LOOPS   PLANNED    ACTUAL  NODE
     30.0    43%      30.0   10000         7         6  Index Only Scan using order_items_cover on order_items i
     28.8    41%      69.1       1      5000      5001  Aggregate
      7.0    10%      40.3       1     60198     59867  Nested Loop
      3.3     5%       3.3       1     10033     10000  Index Scan using orders_city_status on orders o
      0.9     1%      70.1       1      5000        20  Sort
findings: 1
  - Index Only Scan using order_items_cover on order_items i: 10000 loops of 0.003 ms each; reduce the loops, the single step is fast
```

Both estimates are now right, the sequential scan is gone, and the expensive sort before the
aggregate was replaced by hashing. The remaining loops are real work: 10,000 orders.

`examples/delete.sql` deletes 300 rows by primary key. The plan nodes take under 1 ms:

```bash
$ python3 scripts/pg_explain.py examples/delete.json
execution 701.5 ms, planning 0.2 ms, 2 nodes
  SELF ms  SHARE  TOTAL ms   LOOPS   PLANNED    ACTUAL  NODE
      0.2     0%       0.2       1         0         0  ModifyTable on parent
      0.1     0%       0.1       1       300       300  Index Scan using parent_pkey on parent
findings: 1
  - trigger child_pid_fkey: 701.2 ms in 300 calls, not part of any plan node (foreign key without an index?)
```

Each deleted parent row scans the whole child table. `CREATE INDEX ON child (pid)` fixes it.

## Failure cases

- **`not JSON`**: the plan is in text format, or `psql` ran without `-XqAt` and added a header
  and `+` signs. Export it again. If only text output exists, multiply time by loops by hand.
- **`no actual times`**: `ANALYZE` is missing or `TIMING OFF` was used.
- **Very fast nodes with many loops**: PostgreSQL rounds to 0.001 ms, so at 10,000 loops the
  total can be off by 5 ms. Do not act on small differences there.
- **Query is slow in the application but fast here**: the application may use a generic plan.
  Test with `SET plan_cache_mode = force_generic_plan` and `EXPLAIN ANALYZE EXECUTE`.
- **Execution time is much larger than all SELF values together**: look for a `trigger`
  finding, and rerun with `--top 50` to see every node.
- **Parallel plans** divide loops by the launched workers plus the leader. With
  `parallel_leader_participation = off` or uneven workers the times are approximate.
- **InitPlan time** is subtracted from the node that lists it, although a node further down may
  have waited for it. Check the two against each other if an InitPlan is large.
- **Nodes under `LIMIT`** stop early, so fewer rows than planned is not reported as a wrong
  estimate.

## Verify

```bash
python3 scripts/pg_explain.py --self-test
```

It checks hand-computed self times for a nested loop (80 / 15 / 5 ms), a parallel scan and a
CTE, plus `LIMIT` handling, triggers and rejected inputs. For a real plan, `TOTAL ms` of the
root node must be close to `execution`; a large gap means triggers.
