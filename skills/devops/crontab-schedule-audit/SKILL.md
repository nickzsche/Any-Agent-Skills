---
name: crontab-schedule-audit
description: Use when a crontab must be reviewed before a migration, handover or schedule change - finds jobs that fire too often, never fire, share a schedule, run on weekends or outside allowed hours, or break on an unescaped percent sign.
---

# Crontab Schedule Audit

Reads a crontab as text, expands every schedule over a full 28-year calendar cycle and
reports what each job will really do. The result does not depend on today's date. It
does not apply the crontab or check that the commands exist.

Three cron rules are easy to misread, and this skill exists for them:

- `0 9 13 * 5` is **not** Friday the 13th. When day-of-month and day-of-week are both
  restricted, cron runs the job when *either* matches: every 13th and every Friday.
- An unescaped `%` in the command ends the command; the rest becomes its standard input.
  `date +%F` works in a shell and breaks in a crontab.
- `*/45` in the minute field fires at :00 and :45, so runs are 45 and then 15 minutes
  apart. Steps restart at every hour.

## When to use

- Reviewing a server's crontab before a migration, or before handing it over.
- Finding the job that wakes the on-call at 03:00 on a Sunday.
- Enforcing "nothing more often than every 15 minutes" on a shared box.
- Finding two jobs that always start in the same minute, or one that never starts.

Not for: systemd timers, Quartz or cloud schedulers (different field counts and rules),
job duration and overlap (a crontab does not record how long a job takes), or time zone
conversion.

## Inputs

- A user crontab file (`crontab -l > crontab.txt`), or `-` to read stdin.
- `--max-per-day N`: flag jobs with more runs than this on a day they run (default 96).
- `--min-interval MIN`: flag jobs with two runs closer together than this.
- `--weekend`: flag jobs that can run on a Saturday or Sunday.
- `--hours HH-HH`: allowed start hours, end exclusive (`9-17` rejects 17:00). `22-6`
  wraps midnight.
- `--json` for machine output.

## Steps

1. Export the crontab: `crontab -l > crontab.txt`.
2. Run the audit with no policy flags. Everything it reports is worth reading.
3. Fix in this order: `never runs`, `bad field` and `unescaped %` (the job is broken
   today), then `EITHER matches` (the job runs on days nobody expects), then frequency
   and `same schedule`.
4. If there is a policy, run again with `--weekend`, `--hours` or `--min-interval`. These
   flags list matches, not mistakes: a nightly backup is supposed to be outside 9-17.
5. For jobs that share a schedule, move one by a few minutes if both load the machine.
6. Install the corrected file with `crontab crontab.txt`, then audit `crontab -l` again.

## Expected output

Entry and flagged counts, then each flagged line with its line number and problems. Exit
status 0 when nothing is flagged, 1 when something is, 2 on bad input.

## Worked example

```bash
$ python3 scripts/cron_audit.py examples/crontab.txt
Crontab audit (examples/crontab.txt)
entries   8
flagged   6
  ! line 3: */5 * * * * /usr/local/bin/queue-drain
      fires 288x/day (> 96)
  ! line 4: */5 * * * * /usr/local/bin/sync-metrics
      fires 288x/day (> 96)
      same schedule as line 3
  ! line 7: @reboot /usr/local/bin/warm-cache
      runs only at boot, not on a schedule
  ! line 8: 0 9 13 * 5 /usr/local/bin/friday-13th-report
      day-of-month and day-of-week both set: cron runs when EITHER matches
  ! line 9: 0 0 30 2 * /usr/local/bin/feb-cleanup
      never runs: no such date
  ! line 10: 30 10 * * mon-fri tar czf /backup/etc-$(date +%F).tgz /etc
      unescaped % in command: cron cuts the command there, write \%
$ echo $?
1
```

`queue-drain` runs 24 x 12 = 288 times a day. The "Friday 13th" report really runs about
five or six times a month. The `/etc` archive never gets a correct name: cron passes the
shell `tar czf /backup/etc-$(date +`, which is a syntax error. The nightly backup and
`@daily` prune are clean.

With a business-hours policy, `examples/office.txt` shows which jobs break it:

```bash
$ python3 scripts/cron_audit.py examples/office.txt --weekend --hours 9-17 --min-interval 30
Crontab audit (examples/office.txt)
entries   4
flagged   3
  ! line 2: 0 17 * * 1-5 /opt/close-day.sh
      runs outside 9-17h (first at 17:00)
  ! line 3: */45 9-16 * * 1-5 /opt/sync.sh
      runs 15 min apart (< 30)
  ! line 4: 0 10 1 * * /opt/invoice.sh
      runs on a weekend
```

The weekday 09:00 report passes. `*/45` is caught because of its 15-minute gap.

## Failure cases

- **Friday the 13th wanted**: cron cannot express it. Use `0 9 13 * *` and test the
  weekday in the command: `[ "$(date +\%u)" = 5 ] && report`.
- **`/etc/crontab` and `/etc/cron.d/*`** have a user column before the command. Schedules
  are still read correctly, but the user name appears as part of the command.
- **`@reboot`** is always flagged, because it has no schedule to check. Confirm the job is
  meant to run only at boot, then ignore the line.
- **Daylight saving time**: jobs between 01:00 and 03:00 local time can be skipped or run
  twice on change days, depending on the cron implementation. The audit does not flag
  this; move the job or run cron in UTC.
- **`CRON_TZ` or a UTC server**: hours are taken as written. Convert the `--hours` window
  to the server's zone before running.
- **`5/20` (a step on a single number)** is read as `5-59/20`. Some cron implementations
  reject it, so write the range out.
- **`expected 5 schedule fields + command`** on a text line: a comment lost its `#`, or
  the line is a six-field (seconds) schedule from another scheduler.

## Verify

```bash
python3 scripts/cron_audit.py --self-test
```

It checks the either-day rule against January 2000 (Fridays 7, 14, 21, 28 plus the 13th),
seven Feb 29ths in 28 years, `*/45` and midnight-crossing gaps, both Sunday spellings, and
malformed lines. On the server, compare one flagged job with the real log, for example
`journalctl -u cron --since yesterday | grep queue-drain | wc -l`.
