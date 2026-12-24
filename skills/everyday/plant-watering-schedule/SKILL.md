---
name: plant-watering-schedule
description: Use when several houseplants have different watering intervals and you need a single calendar of which plants to water on which day.
---

# Plant Watering Schedule

Turns per-plant watering intervals into one dated calendar. Every plant is watered on the start
date and then every N days after it, so day 0 waters everything and the calendar splits from there.

## When to use

- A mixed collection: succulents every two weeks, basil every two days.
- Handing plant care to someone else for a holiday.
- Checking which plants collide on the same day before a trip.

Not for: seasonal adjustments, soil-moisture sensors, or fertilising (track that separately).

## Inputs

- `--start`: the first watering day, `YYYY-MM-DD`.
- `--days`: how many days to plan, default 30.
- `--plants`: `Name:interval_days,...`, for example `Fern:3,Succulent:14,Basil:2`.

## Steps

1. **List** each plant with its interval in days.
2. **Run**:

   ```bash
   python3 scripts/watering_schedule.py --start 2026-06-01 --days 14 --plants "Fern:3,Succulent:14,Basil:2"
   ```

3. **Follow** the printed days; anything not listed needs no water.

## Expected output

```
Watering days: 9 of 14
2026-06-01  Fern, Succulent, Basil
2026-06-03  Basil
2026-06-04  Fern
2026-06-05  Basil
2026-06-07  Fern, Basil
2026-06-09  Basil
2026-06-10  Fern
2026-06-11  Basil
2026-06-13  Fern, Basil
```

Exit status: 0 on success, 2 on bad input.

## Worked example

```bash
$ python3 scripts/watering_schedule.py --start 2026-06-01 --days 14 --plants "Fern:3,Succulent:14,Basil:2"
Watering days: 9 of 14
2026-06-01  Fern, Succulent, Basil
2026-06-03  Basil
2026-06-04  Fern
2026-06-05  Basil
2026-06-07  Fern, Basil
2026-06-09  Basil
2026-06-10  Fern
2026-06-11  Basil
2026-06-13  Fern, Basil
$ echo $?
0
```

Fern lands on 1, 4, 7, 10, 13 (every third day); Succulent appears only on the first day
because its interval equals the planning horizon.

## Failure cases

- **Interval of 0**: `Fern:0` → exit 2; every plant needs an interval of at least one day.
- **Missed a day**: the schedule is fixed from `--start`. If you skip a day, re-run with a new
  start date rather than trusting the old calendar.
- **Very short intervals**: a one-day plant is watered every day and makes the calendar useless;
  merge such plants into a single "daily" entry.
- **Bad date**: `2026-13-01` → exit 2.

## Verify

```bash
python3 scripts/watering_schedule.py --self-test
```

Asserts the exact four-day pattern for a 2-day and a 14-day plant over one week and that bad
intervals are rejected.
