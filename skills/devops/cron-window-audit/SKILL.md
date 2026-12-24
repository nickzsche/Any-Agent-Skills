---
name: cron-window-audit
description: Use when a crontab has grown and you need to know which jobs fire on weekends, outside business hours, or more frequently than a floor you set, before a change breaks someone's night.
---

# Cron Window Audit

Reads a crontab (file or stdin), computes the next few runs of every job and flags the
ones that land on a weekend, outside an allowed hour window, or run tighter than a
minimum interval. Also catches schedules that never fire, such as February 30th.

## When to use

- Before migrating jobs to a new server or scheduler.
- Finding the job that wakes the on-call at 03:00 on a Sunday.
- Enforcing "no job under 15 minutes" on a shared box.
- Checking that a new `@hourly`-style entry does what you meant.

Not for: `@reboot` and other `@` macros (skipped), seconds-level schedules (cron has
For same-minute collisions, per-day run load and `@reboot` entries use `crontab-schedule-audit`;
this skill only answers *when* a job fires (weekends, outside a window, too tight an interval).
none), time zones (times are taken as the host's local time), or dependencies between
jobs.

## Inputs

- `--crontab FILE`, or crontab text on stdin.
- `--weekend`: flag any run on Saturday or Sunday.
- `--hours HH-HH`: allowed start-hour window, e.g. `9-17`; a run at 17:00 is outside.
- `--min-interval N`: flag jobs whose consecutive runs are closer than N minutes.

At least one of the three checks should be given; with none, the script only reports
jobs that never run or are unparseable.

## Steps

1. **Export the crontab**: `crontab -l > /tmp/cron.txt` (or paste it).
2. **Run**:

   ```bash
   python3 scripts/cron_window.py --crontab /tmp/cron.txt --weekend --hours 9-17 --min-interval 60
   ```

3. **Triage**: "never runs" lines first (a typo such as month 13), then the outside-window
   jobs, then intervals.
4. **Fix** by moving the schedule or accepting the flag; rerun until it prints "OK".

## Expected output

For a crontab with a daily 03:00 backup, a five-minute poll and a Monday 09:00 report:

```
outside window: 0 3 * * * /opt/backup.sh — next 2026-01-01 03:00 Thu
outside window: */5 * * * * /opt/poll.sh — next 2026-01-01 00:05 Thu
interval 0:05:00 < 60 min: */5 * * * * /opt/poll.sh
```

Exit status: 0 when nothing is flagged, 1 when at least one job is flagged, 2 on
usage error.

## Worked example

```bash
$ printf '0 3 * * * /opt/backup.sh\n*/5 * * * * /opt/poll.sh\n0 9 * * 1 /opt/report.sh\n' \
    | python3 scripts/cron_window.py --weekend --hours 9-17 --min-interval 60
outside window: 0 3 * * * /opt/backup.sh — next 2026-01-01 03:00 Thu
outside window: */5 * * * * /opt/poll.sh — next 2026-01-01 00:05 Thu
interval 0:05:00 < 60 min: */5 * * * * /opt/poll.sh
$ echo $?
1
```

The 03:00 backup is outside 9–17 (and lands on a Saturday within a week); the poll
runs every 5 minutes. The Monday report is clean. Moving the backup to `0 10 * * *`
clears its flag; the poll stays flagged until its interval is 60 or more.

## Failure cases

- **Day-of-week 0 vs 7**: both mean Sunday; the audit handles both. `6` is Saturday only.
- **Day-of-month 31**: fires only in 31-day months, never in February — not "never",
  but easy to misread as monthly.
- **`*/5` on the hour field**: that is every five hours, not every five minutes.
- **Host time zone**: the window is checked against local time; a UTC server with a
  "9–17 local" policy needs the hours converted.
- **Silent on @macros**: `@daily` lines are skipped, not audited; expand them to the
  five-field form if you need them checked.

## Verify

```bash
python3 scripts/cron_window.py --self-test
```

Asserts that a five-minute poll and a Monday 09:00 report are clean under
`--weekend` alone, a daily 03:00 job and both Sunday spellings (0 and 7) are flagged
as weekend runs, a 07:00 job is outside 9–17 while 09:00 Monday is inside, a five-minute
poll is flagged under a 60-minute floor while a daily job is not, and a non-crontab
line is ignored.
