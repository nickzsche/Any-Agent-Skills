---
name: iso-week-date
description: Use when a dataset or report uses ISO week numbers like 2026-W01 and you need the calendar dates they cover, or the reverse.
---

# ISO Week Date

Converts between ISO 8601 week dates (`2026-W01`) and calendar dates, and
reports whether a year has 52 or 53 ISO weeks. Weeks run Monday to Sunday and
week 1 is the one containing the first Thursday — so dates at the turn of the
year often belong to the neighbouring year's numbering. The tool does not
guess which convention a file's "week" column uses; check the source.

## When to use

- A sales or incident table is grouped by week number and you need to chart
  it against real dates.
- Checking whether `2026-W53` is a real week before filtering on it.
- Reconciling a "week 1" that starts on 29 December rather than 1 January.

## Inputs

One of:

- `--date YYYY-MM-DD`: returns ISO year-week, ISO weekday, week's Monday.
- `--week YYYY-Www`: returns the seven dates Monday to Sunday.
- `--weeks-in-year YEAR`: returns 52 or 53.

## Steps

1. Confirm the week column is ISO (Monday start, not "week containing Jan 1").
   If dates in early January map to the previous ISO year, it is ISO.
2. Run `python3 scripts/iso_week.py --week 2026-W01` for each distinct week
   label, or `--date` for the row dates.
3. Join the Monday date back onto the table as a sortable key.
4. When grouping new data, derive the week with ISO rules rather than
   `(day_of_year - 1) // 7 + 1`.

## Expected output

For `--date`: ISO week label, ISO day number with weekday name, and the
Monday of that week. For `--week`: seven lines `YYYY-MM-DD  day N`.
For `--weeks-in-year`: the number 52 or 53.

## Worked example

```bash
$ python3 scripts/iso_week.py --date 2026-01-01
iso_week     2026-W01
iso_day      4  (Thursday)
week_monday  2025-12-29

$ python3 scripts/iso_week.py --weeks-in-year 2026
weeks_in_year  53
```

1 January 2026 is a Thursday, so it sits in week 1 even though that week's
Monday is in 2025. 2026 is a long year (53 weeks); 2025 has only 52.

## Failure cases

- **Week 53 requested for a 52-week year**: the script exits 2 with
  `error: 2025 has no week 53` — the upstream system is probably using a
  non-ISO week number.
- **US "week" (Sunday start, week containing Jan 1)**: labels differ by one
  for most of the year; convert those dates first instead of trusting labels.

## Verify

`python3 scripts/iso_week.py --self-test` prints `iso_week: self-test passed`.
