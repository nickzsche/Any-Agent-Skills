---
name: crontab-schedule-audit
description: Use when a crontab needs a check for jobs that fire too often, collide, or only run at boot.
---

# Crontab Schedule Audit

Reads a crontab file, expands the five schedule fields, counts runs per day per
job, and flags anything exceeding a threshold, any two jobs on the exact same
schedule, unknown macros, and `@reboot` entries. It reads text only: it does not
apply the crontab, resolve the environment, or check the commands exist.

## When to use

- Reviewing a server's crontab after a migration or before handing it over.
- Finding why a job overloads a small box — a `*/1` minute job is 1,440 runs.
- Spotting two jobs that always collide at the same minute.
- Auditing `@reboot` entries because they never run on a schedule and can be
  missed after a reboot.

Not for: systemd timers (parse those separately), chained execution, or
For weekend/off-hours/outside-a-window checks use `cron-window-audit`; this skill only looks at
how often each entry fires, which entries share a minute, and `@reboot` lines.
checking whether commands succeed. For very large crontabs, aggregate `* * * * *`
loops by reading the per-entry `per_day`.

## Inputs

- Path to a crontab-style text file (`crontab -l > crontab.txt`).
- `--max-per-day` threshold (default 96, i.e. every 15 minutes).
- Optional `--json`.

## Steps

1. Dump the crontab to a file and pass it in.
2. Read the `entries` and `flagged` counts; entries with `MAILTO`, `PATH`,
   `SHELL` assignments are skipped.
3. For each flagged job, note the two problem kinds: `fires Nx/day` (throughput)
   and `duplicate schedule` (collision). Adjust `--max-per-day` for the box.
4. Replace `@reboot` jobs with a proper schedule or a supervised unit — they
   are flagged because they are invisible to schedule audits.
5. Fix the source crontab, reload cron, and re-run until `flagged 0`.

## Expected output

A summary with entry and flagged counts, then each flagged line indented with
its problems. Exit code 1 if anything is flagged, 0 if clean.

## Worked example

```bash
$ python3 scripts/cron_audit.py examples/crontab.txt
Crontab audit (examples/crontab.txt)
entries   5
flagged   3
  ! */5 * * * * /usr/local/bin/queue-drain
      fires 288x/day (> 96)
  ! */5 * * * * /usr/local/bin/sync-metrics
      fires 288x/day (> 96)
      duplicate schedule (another job at the same time)
  ! @reboot /usr/local/bin/warm-cache
      runs only at boot, not on a schedule
```

`queue-drain` and `sync-metrics` both run every 5 minutes (288 runs/day, over
the 96 default) and collide at the same minute; the nightly backup and `@daily`
prune are clean.

## Failure cases

- **Step values above a range** like `15-45/30`: expanded as expected; a step
  with a bare number (`5/20`) starts at 5 by cron semantics and this tool does
  the same.
- **Day-of-month vs day-of-week** semantics: cron fires when *either* matches
  when both are restricted; the run count here multiplies minute × hour only,
  so it is an upper bound, not an exact per-month total.
- **Commands containing `%`** (cron turns `%` into newline) are not checked;
  quote them in the source crontab.
- **Macros other than the seven standard ones** report `unknown macro` and are
  flagged rather than guessed.
- **Non-cron lines** (e.g. comments with leading whitespace, sourced files)
  may be reported as malformed entries — remove them before auditing.

## Verify

```bash
python3 scripts/cron_audit.py --self-test
```

The self-test checks step/range/list expansion, the 288/day flag, duplicate
schedule detection, `@daily` expansion to one run, and malformed-line reporting.
Run `--json` and confirm the `flagged` count matches the text output.
