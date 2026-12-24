---
name: ceremony-rotator-schedule
description: Use when a recurring duty (on-call, notes-taker, demo) must rotate fairly across people with blackout weeks.
---

# Ceremony Rotator Schedule

Produces a week-by-week rota for a recurring duty so nobody serves twice before
everyone has served once, and people with a blackout week are skipped without
losing their turn. It does not do shift-hour scheduling, time zones or
handover notes.

## When to use

- "Who runs the weekly demo for the next two months?" with two people away
  in specific weeks.
- On-call rotation where the same person should not get two consecutive weeks.
- Any round-robin assignment with per-week exclusions.

Not for: multi-person-per-week staffing, hourly shifts, or skills-based
matching (take the person with the right training).

## Inputs

- `--people` comma-separated names (unique).
- `--weeks` number of weeks to plan.
- `--start` optional first Monday as `YYYY-MM-DD` (must be a Monday).
- `--skip "Name:week"` repeatable; that person cannot take duty that week.
- `--seed` optional integer to shuffle the starting order reproducibly.
- `--json` for machine-readable output.

## Steps

1. List the people and the number of weeks; collect blackout weeks as
   `Name:week` pairs (week numbers are 1-based from the start of the rota).
2. Run the script. Without `--seed`, the roster order you type is the starting
   order; with `--seed`, the order is shuffled deterministically.
3. Publish the table. If a week shows `(no one available)`, add a person or
   remove a skip for that week.
4. Re-run from the current week whenever someone joins, leaves or swaps; the
   "longest wait goes next" rule keeps the history fair.

## Expected output

One row per week: week number, Monday date (or `-`) and the assignee.

## Worked example

```bash
$ python3 scripts/rotate.py --people Ana,Bora,Cem --weeks 4 --start 2026-01-05 --skip "Bora:2"
Week  Start       On duty
--------------------------------------
1     2026-01-05  Ana
2     2026-01-12  Cem
3     2026-01-19  Bora
4     2026-01-26  Ana
```

Bora is unavailable in week 2, so Cem takes it. Bora has now waited the
longest and gets week 3 instead of being pushed to the end.

## Failure cases

- **A person is skipped every week**: `--skip "Bora:1" --skip "Bora:2" ...`
  never assigns Bora; the rota silently cycles the others. Check the skip list
  before trusting the output.
- **Duplicate names** in `--people` raise `duplicate name in --people`.
- **`--start` not a Monday** raises `--start must be a Monday`.
- **A skip names an unknown person** raises `skip names unknown person`.
- **Everyone is skipped in a week**: that row reads `(no one available)` and
  the rotation state is unchanged for the next week.

## Verify

```bash
python3 scripts/rotate.py --self-test
```

Checks plain round-robin order, that a skipped person is served the next
week they are available, that six weeks with one skip still give each of
three people exactly two turns, and that a fully-skipped week yields an
empty assignment.
