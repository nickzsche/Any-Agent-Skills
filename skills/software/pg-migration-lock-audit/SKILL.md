---
name: pg-migration-lock-audit
description: Use when PostgreSQL migration SQL will run on a table that is in use, and you need to know which statements will block reads or writes, rewrite the table or fail, and how to split them.
---

# Postgres Migration Lock Audit

Reads migration files and reports statements that stop traffic on a live table. A migration that
takes milliseconds on a test database can take the site down for four reasons that the SQL does not show:

- **`DEFAULT now()` is free, `DEFAULT gen_random_uuid()` rewrites the table.** Since PostgreSQL 11
  a default with one value for all rows is only stored in the catalog. A volatile function gives
  each row its own value, so every row is written again.
- **Locks last until `COMMIT`.** `NOT VALID` followed by `VALIDATE CONSTRAINT` is the safe
  pattern only if there is a commit between them. Many migration tools put the whole file in one transaction.
- **A waiting `ALTER TABLE` blocks everybody else.** If one long query holds the table, the `ALTER` waits, and every
  later `SELECT` waits behind it, even though the `ALTER` itself needs a millisecond.
- **`CREATE INDEX CONCURRENTLY IF NOT EXISTS` can skip a broken index.** A failed build leaves
  an `INVALID` index with that name, and the next run reports success.

## When to use

- Reviewing a migration for a table that has traffic, or more rows than your test database.
- A deploy caused lock timeouts and you need to find the statement.
- As a CI check on a migrations folder.

Not for: planning the way back (`migration-rollback-plan`), choosing which index to create
(`sql-index-candidate`), slow queries (`pg-explain-triage`), or MySQL, whose locks work differently.

## Inputs

- One or more `.sql` files, or a directory (searched recursively).
- `--tx`: your migration tool wraps each file in a transaction. Check its documentation, because the result
  differs. If migrations are written in Python or Ruby, export the SQL first (`alembic upgrade --sql`,
  `manage.py sqlmigrate`).
- `--json` for machine output.

## Steps

1. Run `python3 scripts/lock_audit.py migrations/`, with `--tx` if it applies.
2. Look up the size of each table named in a finding. On a table with a few thousand rows a scan is
   too short to matter.
3. Fix by rule:

   | Rule | Replace with |
   | --- | --- |
   | `rewrite` (new column) | Add the column without a default, `SET DEFAULT` for new rows, then backfill in batches |
   | `rewrite` (type) | New column, trigger to copy writes, backfill, swap |
   | `constraint-scan` | `ADD ... NOT VALID`, commit, `VALIDATE CONSTRAINT` |
   | `not-null-scan` | Validated `CHECK (col IS NOT NULL)`, then `SET NOT NULL`, then drop the check |
   | `constraint-builds-index` | `CREATE UNIQUE INDEX CONCURRENTLY`, then `ADD CONSTRAINT ... USING INDEX` |
   | `index-blocks-writes` | `CREATE INDEX CONCURRENTLY`, outside a transaction |
   | `lock-held` | Move the slow statement to its own transaction |
   | `no-lock-timeout` | `SET lock_timeout = '2s'` first, and retry the migration when it fails |

4. Run the audit again, then run both versions on a copy with a realistic number of rows and `\timing on`.

## Expected output

One line per finding, `file:line: LEVEL rule: message`, in the order of the file, then a count. `HIGH` blocks
or fails for certain on a large table; `MEDIUM` depends on something the SQL does not show. Exit
status 0 when clean, 1 with findings, 2 when a file cannot be read or parsed.

Tables created in the same file are skipped, because nothing else uses them yet.

## Worked example

`examples/before.sql` already uses `NOT VALID`, and still blocks the table:

```bash
$ python3 scripts/lock_audit.py examples/before.sql
examples/before.sql:3: MEDIUM no-lock-timeout: waits for ACCESS EXCLUSIVE on orders without lock_timeout; while it waits, later queries on the table queue behind it
examples/before.sql:4: HIGH rewrite: ADD COLUMN public_id: default gen_random_uuid() differs per row, so orders is rewritten under ACCESS EXCLUSIVE; add it without that, then backfill in batches
examples/before.sql:7: HIGH lock-held: VALIDATE scan runs while line 3 still holds ACCESS EXCLUSIVE on orders; commit first
examples/before.sql:8: HIGH not-null-scan: SET NOT NULL reads all of orders under ACCESS EXCLUSIVE unless a validated CHECK (customer_id IS NOT NULL) already exists
examples/before.sql:9: HIGH index-blocks-writes: CREATE INDEX blocks writes to orders until it is built; use CONCURRENTLY
1 file(s), 5 finding(s)
$ echo $?
1
```

Line 3 (`DEFAULT now()`) is not a rewrite. It takes the lock that is then held during
all the slow lines. `examples/after.sql` reaches the same constraints in separate steps:

```bash
$ python3 scripts/lock_audit.py examples/after.sql
1 file(s), 0 finding(s)
```

The same file is wrong for a tool that adds its own transaction:

```bash
$ python3 scripts/lock_audit.py --tx examples/after.sql
examples/after.sql:12: HIGH lock-held: VALIDATE scan runs while line 4 still holds ACCESS EXCLUSIVE on orders; commit first
examples/after.sql:15: HIGH lock-held: VALIDATE scan runs while line 4 still holds ACCESS EXCLUSIVE on orders; commit first
examples/after.sql:19: HIGH concurrently-in-tx: CONCURRENTLY fails inside a transaction
examples/after.sql:20: HIGH concurrently-in-tx: CONCURRENTLY fails inside a transaction
1 file(s), 4 finding(s)
```

Measured on PostgreSQL 17.12 with 2,000,000 rows in `orders`: `before.sql` held `ACCESS EXCLUSIVE`
for about 17 seconds, 14.8 of them for the `gen_random_uuid()` column. In `after.sql` the two
`VALIDATE` steps (546 and 180 ms) and the index build (1.5 s) allow reads and writes, and `SET NOT NULL` took 4 ms.

## Failure cases

- **`SET NOT NULL` is reported, but the check was validated in an earlier migration**: each
  file is read alone. Confirm with `SELECT convalidated FROM pg_constraint WHERE conname = '...'`
  and ignore the finding.
- **`type-change`**: `varchar(10)` to `varchar(20)` or `text` is free, `text` to `varchar(20)`
  rewrites. The old type is not in the SQL. On a copy, compare
  `SELECT relfilenode FROM pg_class WHERE relname = '...'` before and after. A changed number means a rewrite.
- **`maybe-rewrite`**: the default calls a function the script does not know. Run
  `SELECT provolatile FROM pg_proc WHERE proname = '...'`; `v` means the table is rewritten.
- **`not-inspected`**: SQL inside `DO` blocks and functions is not read. Review it by hand.
- **`unterminated quote at line N`**: often a data dump with `COPY ... FROM stdin`. Audit the schema part only.
- **Migration fails with `canceling statement due to lock timeout`**: this is the timeout doing its
  job. Retry later, and look for the blocker with `SELECT pg_blocking_pids(pid), query FROM pg_stat_activity`.
- **Partitioned tables** need other steps: `CREATE INDEX CONCURRENTLY` is not allowed on the parent. Build it on
  each partition and attach it.

## Verify

```bash
python3 scripts/lock_audit.py --self-test
```

Its table of 29 statements was measured on PostgreSQL 17, not predicted: `relfilenode` for rewrites, `pg_stat_get_xact_numscans`
for scans and `pg_locks` for lock modes. To check one statement of your own, on a copy:

```sql
BEGIN;
SELECT relfilenode FROM pg_class WHERE relname = 'orders';
ALTER TABLE orders ADD COLUMN x uuid DEFAULT gen_random_uuid();
SELECT relfilenode FROM pg_class WHERE relname = 'orders';
SELECT mode FROM pg_locks WHERE relation = 'orders'::regclass AND pid = pg_backend_pid();
ROLLBACK;
```

After the migration, `SELECT indexrelid::regclass FROM pg_index WHERE NOT indisvalid` must return no rows.
