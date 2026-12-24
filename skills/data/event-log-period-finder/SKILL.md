---
name: event-log-period-finder
description: Use when a timestamped event log needs its dominant cycle (daily, weekly) identified.
---

# Event Log Period Finder

Bins timestamped events into hourly counts and scores candidate periods
(1–168 h by default) by autocorrelation at that lag, then reports the
smallest period that ties the maximum. Answers "is this traffic daily or
weekly?" before you pick a forecasting model or an alerting baseline. It
does not find multiple overlapping cycles or sub-hourly seasonality.

## When to use

- Web request logs, error counts, sensor triggers, ticket arrivals.
- Choosing between a 24 h and 168 h window for anomaly detection.
- Deciding whether a "drop" at 03:00 is a real incident or just the daily
  low.

Not for: irregular sampling with large gaps (interpolate first), very short
logs (under two full cycles), or finding trend (use a moving average).

## Inputs

- CSV with an ISO-8601 timestamp column (default name `ts`; override with
  `--col`). One row per event.
- `--min-period` / `--max-period` candidate range in hours.
- `--json` for machine-readable output.

Candidates longer than half the data span are skipped; a 10-day log cannot
say anything about a 30-day cycle.

## Steps

1. Export events with timestamps; make sure the column is ISO-8601
   (`2026-01-05T13:00:00`).
2. Run the script. Read the best period and its autocorrelation.
3. A daily pattern also scores ~1.0 at 48 h, 72 h, ...; the script reports
   the smallest tying period so you get 24, not 48.
4. Compare with the top-3 list: if 24 h and 168 h both score high, traffic
   has both a daily and a weekly cycle — model both (for example, compare
   against the same weekday last week).
5. Autocorrelation under ~0.3 means no usable cycle; use a flat baseline.

## Expected output

Event count and data span, the best period with its autocorrelation, and
the top three candidates.

## Worked example

```bash
$ python3 scripts/period_finder.py examples/events.csv
Events binned        28 events over 318 h
Best period          24 h (autocorr +1.00)
Top 3 candidates
    24 h   autocorr +1.000
    48 h   autocorr +1.000
    72 h   autocorr +1.000
```

Twenty-eight events at 09:00 and 14:00 on fourteen days produce a perfect
score at 24 h and at every multiple; the script picks 24. A real log will show 0.6–0.9, and the 48 h score will be
slightly lower than 24 h because of daily noise.

## Failure cases

- **Fewer than two cycles of data** raises `series too short for requested
  period range`; widen the date range or lower `--max-period`.
- **Dense events that fill every hour** (thousands per day) flatten the
  hourly bins and every lag scores near 0; bin by minute or look at a
  longer period instead.
- **Timestamps that are not ISO-8601** (`05/01/2026 13:00`) raise
  `ValueError` from `fromisoformat`; normalise the export first.
- **A single weekly burst** in an otherwise random log can make 168 h win;
  check the event count per bin before believing a period.

## Verify

```bash
python3 scripts/period_finder.py --self-test
```

Checks a pure daily series reports 24 (not 48), a pure weekly series
reports 168, random noise stays below 0.6, and a one-event log raises.
