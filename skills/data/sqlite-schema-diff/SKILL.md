---
name: sqlite-schema-diff
description: Use when a SQLite database's schema changed between two files or two backups and you need to know exactly what changed before running a migration. Compares tables, columns, types and indexes and reports additions, removals and type changes.
---

# SQLite Schema Diff

Two SQLite files, one question: what changed? This compares the live schema of each database
and prints a line-item diff — tables and indexes added or removed, columns added or dropped,
type and nullability changes — so a migration review starts from facts.

## When to use

- Before/after a release: a backup of the old DB and the current one, and you want the delta.
- Someone shipped an unversioned schema change and the migration files disagree with reality.
- Verifying a migration ran fully instead of assuming it did.
- Checking that a copied database kept its indexes and constraints.

Not for: SQLite → Postgres/MySQL translation, or data (row-level) differences. Also not a
data migration tool: it only reads `sqlite_master` and `PRAGMA table_info`.

## Inputs

- `old.db` and `new.db` (a missing file is an error, not an empty schema).
- Optional `--quiet` to print only the differences.

## Steps

1. Run the comparison:

   ```bash
   python3 scripts/schema_diff.py old.db new.db
   ```

2. Read the diff in this order:
   - `+ table` / `- table` — new or dropped tables. A dropped table is a data loss event
     unless the data moved; confirm before deploying.
   - `+ column` / `- column` — SQLite cannot drop a column before 3.35 and never changes a
     type in place; each of these means a table rebuild (`CREATE TABLE new … INSERT SELECT …
     RENAME`). Plan for the copy cost and the index rebuild.
   - `~ column` — same name, different type/notnull/default. Type changes in SQLite are just
     affinity, so state the intent rather than assuming the server enforces it.
   - `+ index` / `- index` — a missing index on a foreign key column is the usual cause of a
     sudden slowdown after a migration.
3. Take a copy of `new.db` and rehearse the rebuild if any table changed shape.
4. Re-run the diff on the rehearsed copy: the output should be empty.

## Expected output

```
old.sqlite -> new.sqlite
  + table  invoices
  - index  idx_orders_user
  ~ orders.status  TEXT -> TEXT NOT NULL
  + column invoices.total_cents (INTEGER NOT NULL DEFAULT 0)
  + index  idx_invoices_customer
5 changes
```

Exit code 0 when the schemas match, 1 when there are differences, 2 on an unreadable file.

## Worked example

Build two schemas that differ by one added table, one added column and one dropped index
(`python3 -c` keeps this dependency-free — the `sqlite3` CLI is optional):

```bash
python3 - <<'PY'
import sqlite3
a = sqlite3.connect("/tmp/v1.db")
a.executescript("CREATE TABLE orders(id INTEGER PRIMARY KEY, status TEXT, total INTEGER);"
                "CREATE INDEX idx_orders_user ON orders(status);"
                "CREATE TABLE users(id INTEGER PRIMARY KEY, email TEXT NOT NULL);")
b = sqlite3.connect("/tmp/v2.db")
b.executescript("CREATE TABLE orders(id INTEGER PRIMARY KEY, status TEXT NOT NULL, total INTEGER);"
                "CREATE TABLE users(id INTEGER PRIMARY KEY, email TEXT NOT NULL);"
                "CREATE TABLE invoices(id INTEGER PRIMARY KEY, total_cents INTEGER NOT NULL DEFAULT 0);"
                "CREATE INDEX idx_invoices_customer ON invoices(id);")
PY

$ python3 scripts/schema_diff.py /tmp/v1.db /tmp/v2.db
v1.db -> v2.db
  + table  invoices
  ~ orders.status  notnull False -> True
  + index  idx_invoices_customer
  - index  idx_orders_user
4 changes

$ python3 scripts/schema_diff.py /tmp/v2.db /tmp/v2.db
v2.db -> v2.db
no schema differences
```

## Failure cases

- **Databases created with different `PRAGMA user_version` but identical schema** report no
  differences — the diff is structural on purpose. Track version stamps separately.
- **Attached databases / TEMP schema objects** are ignored; only `main` is compared.
- **Row-level changes are invisible.** A column that exists in both with different data does
  not show up; use `sqldiff` (SQLite's own tool) for content comparison.
- **WAL files not checkpointed**: comparing a `.db` while a writer has uncommitted WAL content
  can show the old schema. Close writers or copy `.db` + `.db-wal` together.
- A file that is not a SQLite database raises `sqlite3.DatabaseError` and the script exits 2
  with the message rather than reporting an empty schema.

## Verify

```bash
python3 scripts/schema_diff.py --self-test
```

Builds two throwaway databases, asserts the reported additions/removals/type changes match
the intended set, that identical schemas print no differences (exit 0), and that a non-database
file exits 2.
