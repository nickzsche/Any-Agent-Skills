---
name: sqlite-bloat-report
description: Use when a SQLite database file has grown and you need to know which tables hold the space and how much a VACUUM would reclaim.
---

# SQLite Bloat Report

Reports a SQLite file's page size, page count, free (freelist) pages and the
largest tables by bytes — from `dbstat` when the build supports it, otherwise
by row count. It measures; it does not reclaim space (run `VACUUM` yourself)
or explain why a table grew.

## When to use

- A 2 GB app.db after deleting most rows — how much is reclaimable?
- Deciding whether `VACUUM` or `AUTO_VACUUM` is worth it.
- Finding which table dominates a backup's size.

Not for: query tuning or index analysis — use `EXPLAIN QUERY PLAN` for that.

## Inputs

Path to the database file (opened read-only, so it is safe on a live copy).
`--top N` limits the table list (default 10). `--json` for machine output.

## Steps

1. Copy the file if the app is writing to it; the tool opens read-only but a
   mid-write snapshot can be inconsistent.
2. Run `python3 scripts/sqlite_bloat.py app.db` (try it on `examples/app.db` first).
3. Compare `reclaimable_bytes` with the file size; if it is a large fraction,
   schedule a `VACUUM` (which needs free space equal to the file size).
4. Look at the top tables: a big `logs` or `events` table is usually the
   culprit — archive or prune it first.

## Expected output

One summary line (file size, pages, free bytes) and a ranked table list.

## Worked example

`examples/app.db` is a 66-page (1 KiB pages) file whose `events` table had 400
rows, 250 of which were deleted. The freed pages stay in the freelist until a
`VACUUM`, so more than half the file is reclaimable:

```bash
$ python3 scripts/sqlite_bloat.py examples/app.db --top 3
File 67,584 B  pages 66 x 1024  free 36,864 B (VACUUM reclaims)
  events                                  23,552 B
  users                                    3,072 B
  sessions                                 3,072 B
```

## Failure cases

- **`dbstat` unavailable** (some minimal builds): the tool falls back to row
   counts, which do not reflect actual bytes; the header still shows the
   real file size.
- **File is not a database** or is locked exits 2.
- **WAL mode**: uncheckpointed WAL frames are in `app.db-wal`, not counted;
   checkpoint first for a true picture.
- **Free pages with no table growth** after a VACUUM are normal page overhead.

## Verify

```bash
python3 scripts/sqlite_bloat.py --self-test
```

The self-test builds a temporary database, deletes half the rows and checks
the table ranking and the reclaimable-bytes arithmetic.
