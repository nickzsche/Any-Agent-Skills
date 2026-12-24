---
name: exam-countdown-review
description: Use when a fixed exam date and item count must be turned into a daily new-item pace and spaced review days.
---

# Exam Countdown Review

Turns days-until-exam and item count into a daily pace for new material and the
days on which to review, using 1/3/7/14/30-day spacing. It does not schedule
individual items or track recall — it gives the rhythm, not the flashcard list.

## When to use

- A fixed-date exam is 2–6 weeks away and the material is a known list.
- You want review days placed so the last one lands before the exam, not after.
- Comparing a 10-day and a 20-day plan for the same material.

Not for: open-ended learning without a date, or subjects where items depend
heavily on each other (maths sequences) — order those manually.

## Inputs

- `--days` days until the exam.
- `--items` number of items (cards, formulas, vocabulary).
- `--sessions` review sessions per day, default 4.
- `--retain` share of items still recalled at each review, default 0.8.
- Optional `--json`.

## Steps

1. Count the items and the days left.
2. Run the script; `new items per day` is the pace for unseen material.
3. Put the review days into the calendar; each covers everything due.
4. Re-run weekly as the date approaches to keep the pace honest.

## Expected output

Review days, new items per day, and reviews per session.

## Worked example

```bash
$ python3 scripts/exam_countdown.py --days 14 --items 200
review days: 1, 3, 7, 14
new items per day: 14.3
reviews per session: 10.0
```

Two hundred items over 14 days is ~14 new items a day; with four sessions a day
each session re-checks about 10 forgotten items. The day-14 review lands on
exam day — treat it as a final pass.

## Failure cases

- **`--days 0` or `--items 0`** raises `ValueError`.
- **`--retain` outside (0, 1]** raises `ValueError`.
- **Very short horizons** (< 7 days) drop the later intervals; the list is only
  the standard spacing that fits.
- **Retain is an estimate** — if recall is worse than 0.8, review sessions run
  longer than shown; re-run with a lower `--retain`.

## Verify

```bash
python3 scripts/exam_countdown.py --self-test
```

Checks the 14-day plan (review days, pace, reviews per session), a 2-day plan,
and rejection of zero days.
