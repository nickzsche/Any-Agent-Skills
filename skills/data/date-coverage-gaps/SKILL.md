---
name: date-coverage-gaps
description: Use when a set of date ranges such as backups, log exports, insurance periods, shifts or subscriptions must fully cover a reference period, and you need the uncovered gaps and any overlaps listed.
---

# Date Coverage Gaps

Given a reference period and a list of inclusive date ranges, this lists every day that
is not covered and every pair of ranges that overlap. Use it to prove that backups,
exports or shifts really cover the whole month, or to find double-booked intervals.

## When to use

- Verifying that daily backups exist for every day of a quarter.
- Checking that log exports or billing periods have no missing days.
- Auditing on-call shift rosters or holiday coverage for holes.
- Finding overlapping subscriptions or reservations.

Not for: time-of-day granularity (this works in whole days), recurrence rules (expand
them to concrete ranges first), or ordering (ranges are sorted automatically).

## Inputs

- `--start`, `--end`: the reference period, `YYYY-MM-DD`, inclusive.
- `--ranges`: comma-separated `YYYY-MM-DD:YYYY-MM-DD` pairs, inclusive. Order does not
  matter; a reversed pair is normalised.

## Steps

1. **Collect the ranges** from the backup listing, export manifest or roster.
2. **Run**:

   ```bash
   python3 scripts/coverage_gaps.py --start 2026-01-01 --end 2026-12-31 --ranges 2026-01-01:2026-03-31,2026-04-10:2026-12-31
   ```

3. **Fix the gaps** first; overlaps are usually harmless for coverage but matter for
   billing or double-booking.
4. **Rerun** until it prints "Gaps: none" and exits 0.

## Expected output

```
Period 2026-01-01..2026-12-31 (365 days)
Gaps (1):
  2026-04-01..2026-04-09 (9 days)
Overlaps: none
```

Exit status: 0 when the period is fully covered with no overlaps, 1 when there are
gaps or overlaps, 2 on invalid input (bad date, start after end).

## Worked example

A year of backups with two exports, the second starting late:

```bash
$ python3 scripts/coverage_gaps.py --start 2026-01-01 --end 2026-12-31 --ranges 2026-01-01:2026-03-31,2026-04-10:2026-12-31
Period 2026-01-01..2026-12-31 (365 days)
Gaps (1):
  2026-04-01..2026-04-09 (9 days)
Overlaps: none
$ echo $?
1
```

Nine days in April are unprotected. Add `2026-04-01:2026-04-09` to the ranges and the
result is "Gaps: none", exit 0. Add a range that starts on 2026-03-30 and an
"Overlaps (1)" block appears.

## Failure cases

- **Inclusive vs exclusive ends**: a range ending 03-31 covers 03-31; a tool that
  exports through "the start of 04-01" leaves 03-31 uncovered.
- **Leap years**: 2026 is not a leap year; 2028-02-29 must be in the ranges or it shows
  as a gap.
- **Ranges outside the period**: ignored; a range ending before `--start` does not help.
- **Reversed pair**: `2026-05-01:2026-04-01` is treated as 04-01 to 05-01, not an error.
- **Start after end**: exit 2.

## Verify

```bash
python3 scripts/coverage_gaps.py --self-test
```

Asserts a 9-day gap for the worked example, no gaps when one range covers the period,
gaps at both ends when only a middle week is covered, an overlap between adjacent
ranges, and none between ranges that touch but do not overlap.
