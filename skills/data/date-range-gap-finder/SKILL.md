---
name: date-range-gap-finder
description: Use when a dated CSV may have missing days, weeks, or months between its first and last row.
---

# Date Range Gap Finder

Scans one date column in a CSV and reports which dates are missing between the
first and last observation, which dates appear more than once, and which values
cannot be parsed. It checks continuity of the calendar only; it does not judge
whether a gap is an outage or expected.

## When to use

- A daily metrics export looks short and you need the exact missing days.
- A monthly report series might have skipped a month before a trend chart.
- Ingest validation: duplicate dates in an events file usually break joins.
- Checking a subscription, attendance, or sensor log for holes.

Not for: irregular schedules (business days, trading days, hourly data) or
timezone-shifted timestamps. For weekly data, pick the weekday the series is
anchored on; the first row defines the anchor.

## Inputs

- `--csv` file with a header row.
- `--column` date column name (default `date`).
- `--freq` one of `day`, `week`, `month` (default `day`).
- Dates may be `YYYY-MM-DD`, `YYYY/MM/DD`, or `DD.MM.YYYY`.

## Steps

1. Run the script against the file and confirm the printed `range` and
   `(N dates)` lines look like the series you expect.
2. Read `missing` first — each listed date is a hole the series should fill.
   For `month` frequency the anchor day is the first row's day (e.g. the 31st
   rolls to the last day of shorter months).
3. Check `duplicate dates`; one row per date is the assumption behind most
   downstream joins.
4. Check `unparseable`; any entry there means a bad export or mixed formats.
5. Use `--json` to pipe gaps into a follow-up query or a ticket.

## Expected output

Fixed-width summary: range with count, `missing` list (first 20, then
`... N more`), `duplicate dates`, `unparseable`. Exit code 1 when gaps or
unparseable values exist, 0 when clean, 2 when the column is missing.

## Worked example

```bash
$ python3 scripts/date_gaps.py --csv examples/events.csv --column date
Date gaps (daily, column 'date')
range           2026-12-01 .. 2026-12-06 (5 dates)
missing         1
  - 2026-12-04
duplicate dates 1
  - 2026-12-03
unparseable     0
```

Five distinct dates span six calendar days, so 2026-12-04 is missing; the
2026-12-03 row was imported twice. Exit code is 1.

## Failure cases

- **Column name wrong**: exits 2 and prints the header columns it found.
- **Empty series or all unparseable**: `dates 0`, and `first`/`last` are null in
  JSON; the script then treats every value as unparsed.
- **Month-end anchors**: a series starting 2026-01-31 expects 2026-02-28 and
  2026-03-31 (the first date's day, clamped to each month's length). If your reporting
  actually lands on the 28th every month, re-anchor or use the `day` frequency.
- **Irregular cadence** (weekdays only, every 4 weeks): the tool will report
  false gaps; switch frequency or filter the CSV to the expected dates first.
- **Mixed formats in one column** are accepted per row, but `DD.MM.YYYY` can be
  ambiguous — normalise upstream if that is a risk.

## Verify

```bash
python3 scripts/date_gaps.py --self-test
```

The self-test checks gap and duplicate detection, unparseable capture, month
rollover anchoring, and weekly gaps. Run with `--json` and confirm the printed
`gaps` list matches the text output.
