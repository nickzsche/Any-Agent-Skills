---
name: migration-rollback-plan
description: Use when a database or data migration must be deployable with a way back, and "take a backup" is the current rollback plan. Writes a step-by-step migration with a verification gate and a real rollback path per step.
---

# Migration Rollback Plan

Every migration is two changes: the forward one and the way back. Teams plan the first and
improvise the second at 02:00. This produces the ordered steps, the check after each one,
and the specific rollback that returns to the previous state.

## When to use

- A schema or data migration is about to run on production data.
- A backfill touches millions of rows and will run for minutes or hours.
- Someone proposed "rename the column and deploy together" — it needs this.
- Post-incident: the migration ran and nobody knew how to undo it. Write it down now.

Not for: greenfield schemas with no data (just run it), or purely additive nullable columns
that cannot break a reader (still list them, but the plan can be short).

## Inputs

- The forward migration (DDL + any data backfill) and its expected runtime.
- What reads and writes the affected tables, including jobs, reports and other services.
- Your database engine's transactional DDL support (Postgres yes, MySQL no for most DDL).
- A restore mechanism that has been *tested* — a backup that has never been restored is
  not a rollback.

## Steps

1. **Classify the migration** by reversibility:
   - *Expand-only* (add nullable column, add table, add index): forward-safe, rollback is
     `DROP`, no data loss.
   - *Contract* (drop column, tighten constraint, rename): irreversible without a snapshot.
     Requires a snapshot taken immediately before, plus a written restore procedure.
   - *Backfill* (data rewrite): reversible only if you keep the old values (shadow column,
     or a copy table of key + old value).
2. **Split multi-phase migrations** so the app is compatible at every phase: expand (add) →
   dual-write → backfill → switch reads → contract (drop) in a later deploy. Each phase ships
   and verifies alone.
3. **Write the forward steps as commands or exact statements**, each with: expected duration,
   verification query, and rollback statement. Not prose.
4. **Choose the rollback per step**, not per migration:
   - `DROP COLUMN` / `DROP TABLE` for added things (after confirming no reader uses them).
   - Restore from snapshot: state the restore target, the downtime implied, and who does it.
   - Reverse backfill: run the counter-update from the saved copy, then verify row counts.
5. **Set the verification gates**: row counts before/after, a checksum or sample of critical
   columns, and one application-level read of the migrated data (the API call, the report
   that uses the table). "Query returned" is not verification.
6. **Decide the abort threshold in advance**: e.g. "if backfill exceeds 15 minutes or error
   count > 0, stop and roll back" — written before the run so nobody debates it live.
7. **Dry-run on a copy** with production-sized data if possible, and record actual runtime.
   Then the production estimate is a number, not a hope.
8. **Leave the evidence**: timestamps, gate outputs, the snapshot id. The next person needs
   to know what state the system is in if they take over mid-migration.

## Expected output

```
migration: orders.status -> orders.state (rename) + backfill from vendor_status
engine: postgres 15 (transactional DDL ok)
phases:
 1 expand   ADD COLUMN state TEXT NULL                       ~2s   gate: column exists
 2 dual-write  app writes both status and state              deploy, gate: mismatch count == 0
 3 backfill UPDATE orders SET state = map(status) WHERE state IS NULL
              batches of 10k, ~4 min                             gate: state NOT NULL count = total
                                                                 checksum: sum(hashtext(state)) matches dry run
 4 switch reads   app reads state only                       deploy, gate: error rate flat 10 min
 5 contract   DROP COLUMN status                             ~3s   gate: no reader in pg_stat_statements
rollback per phase:
 1 DROP COLUMN state ; 2 revert app ; 3 UPDATE from saved copy orders_status_backup(id,status)
 4 revert app ; 5 restore snapshot snap-2026-12-24-0200 (downtime ~20 min, DBA approved)
abort if: backfill > 15 min, or mismatch count > 0, or error rate > 0.5%
```

## Worked example

A 3.1M-row `orders` table rename above: phases 1–2 shipped Tuesday with no downtime. Phase 3
ran in 10k batches, 4 minutes, verified by count plus a checksum compared with the dry run on
a copy. Phase 4 sat for a week with error rate watched. Phase 5 dropped the old column after
`pg_stat_statements` showed no reads for seven days. Total rollback for phase 3, if it had
failed: restore the shadow `orders_status_backup` table, 90 seconds.

## Failure cases

- **No transactional DDL (MySQL, SQLite partial)**: a failed multi-statement migration can
  leave half-applied state. Split into one statement per step and verify between each.
- **Backfill with a `WHERE` that matches more rows than expected** (a `NULL` mapping case)
  silently corrupts data. Always dry-run and compare the count against the expected mapping
  total; abort on mismatch.
- **Restore-from-snapshot rollback loses everything written since the snapshot.** During a
  long migration that is the whole window — compensate by writing new rows to both shapes
  during the window (dual-write), not by taking a fresher snapshot.
- **Locks**: adding a column with a default rewrites the table on older Postgres and MySQL
  versions, blocking writes for minutes. Check the version's rules before assuming additive
  = instant.
- **Dropping the old column before readers are gone** (a cron job nobody remembered) is the
  classic irreversible step. Verify with query stats for a full business cycle, including
  monthly reports.

## Verify

- Every phase lists a verification gate with a measurable success condition.
- At least one phase's gate is an application-level read, not just SQL.
- The rollback for the *data* phase names where the old values live (shadow table or
  snapshot) and has been exercised once on a copy.
- The abort threshold is written down before the run.
- After completion, `pg_stat_statements` (or equivalent) shows no reads of the dropped
  object for one full business cycle.
