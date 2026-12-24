---
name: backup-retention-math
description: Use when checking how many restore points a GFS backup policy actually keeps.
---

# Backup Retention Math

Simulates a grandfather-father-son retention policy (last N daily days, last N
Sunday backups, last N first-of-month backups — the union) over a date window
and reports how many restore points survive and the oldest/newest kept dates.
Answers "does 7 daily + 4 weekly + 12 monthly really keep a year?" with numbers
instead of guesses.

## When to use

- Designing a backup policy and checking the worst-case number of restore
  points (and therefore disk usage).
- Verifying an auditor's claim that "we keep 12 monthly backups".
- Comparing 30-day vs 365-day retention windows.
- Noticing that daily=7 and weekly=4 overlap: you only gain 3 older weeklies.

## Not for: 
- actual backup software config (this is arithmetic only), incremental vs full
  size differences, or cloud lifecycle rules (S3/Glacier tiers).
- Deduplicating across policies beyond the union of the three schedules.

## Inputs

- `--start YYYY-MM-DD` first day in the window.
- `--days` window length (default 365).
- `--daily N` most recent N days kept (default 7).
- `--weekly N` last N Sunday backups kept (default 4).
- `--monthly N` last N first-of-month backups kept (default 12).

## Steps

1. Pick the window: usually one year ending today; the script ends at
   `start + days - 1`.
2. Run `python3 scripts/retention_math.py --start 2026-01-01 --days 365`.
3. Compare `restore points` with `raw days kept` — the difference is overlap
   between daily/weekly/monthly slots (e.g. the most recent Sunday is also in
   the last 7 days).
4. Multiply restore points by backup size for storage; check `oldest kept`
   covers your required recovery window.
5. Adjust N and re-run to see the effect of each tier.

## Expected output

`window`, `policy`, `restore points`, `oldest kept`, `newest kept`, and
`raw days kept` (sum of the three N values before dedupe).

## Worked example

```bash
$ python3 scripts/retention_math.py --start 2026-01-01 --days 365 --daily 7 --weekly 4 --monthly 12
window           2026-01-01 .. 2026-12-31 (365 days)
policy           daily=7 weekly=4 monthly=12
restore points   22
oldest kept      2026-01-01
newest kept      2026-12-31
raw days kept    23 (before dedupe)
```

Only 22 unique backups, not 7+4+12=23: the last Sunday (Dec 27) is already in
the last 7 days. The oldest backup is the Jan 1 monthly — exactly 12 months.

## Failure cases

- **Weekly is Sunday-only**: `--weekly` keeps the last N Sundays; a weekly
  cadence on another weekday is not modelled — shift the window or translate
  the policy.
- **Month start is day 1**: a policy that keeps "last Saturday of month"
  cannot be expressed; first-of-month is the model.
- **Partial months**: in a window shorter than N months there are fewer firsts;
  the script keeps all available.
- **Retention counts 0** disable that tier; all-zero keeps 0 points.
- **Days must be positive**; zero/negative days or negative tier counts raise
  ValueError and exit 1.
- **Backups don't start on `--start`**: if the first backup is later, pass that
  date as `--start`; the script assumes a backup exists on every day of the
  window.
- **Timezones/DST** are ignored (dates only); a backup at 23:30 UTC vs local
  midnight could land on a different day for weekly/monthly tagging.

## Verify

```bash
python3 scripts/retention_math.py --self-test
```

Asserts 11 kept points for a 30-day window (7 daily + 3 extra Sundays + Jan 1),
22 for a 365-day year ending Dec 31, single-day window with all tiers 0 → 0,
daily=10 covering everything, and ValueError on zero days or negative counts.
