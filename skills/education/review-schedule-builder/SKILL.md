---
name: review-schedule-builder
description: Use when a list of study topics with confidence levels and an exam date needs a spaced review calendar. Schedules expanding intervals per topic from mastery, capped by the exam date, and prints a date-by-date plan.
---

# Review Schedule Builder

Cramming schedules every topic the night before; spaced review schedules each topic
so weak ones come back sooner and strong ones don't crowd the calendar. This takes a
topic list with mastery 1–5 and an exam date, derives per-topic intervals (1, 2, 4,
7, 10 days, doubling), and prints a merged daily plan ending at the exam.

## When to use

- Preparing for an exam with a defined topic list and limited days.
- Building a revision calendar for a course, certification or language test.
- Converting "I should review everything" into specific dates.
- Rebalancing after a practice test: update mastery values and regenerate.

Not for: full flashcard scheduling (SM-2 handles per-card recall; this operates per
topic), study-time estimation per session, or when the exam date is unknown.

## Inputs

- CSV with columns `topic,mastery` (mastery integer 1–5; 1 = weak, 5 = strong).
- `--exam YYYY-MM-DD`: last date reviews may be scheduled.
- `--start YYYY-MM-DD`: first review day (defaults to today).
- `--max-reviews N`: cap per topic (default 5).

First interval by mastery: 1 → 1 day, 2 → 2, 3 → 4, 4 → 7, 5 → 10; each subsequent
interval doubles. Reviews past the exam date are dropped.

## Steps

1. **List topics with an honest mastery score** (1 = can't explain it, 3 = can solve
   with notes, 5 = can teach it). Keep topics granular — one skill or chapter each.
2. **Run the scheduler**:

   ```bash
   python3 scripts/review_schedule.py topics.csv --exam 2027-01-10 --start 2027-01-01
   ```

3. **Read the date-by-date plan**. All topics get their first pass on day 1; weak
   topics return the next day and then double out. Each line shows the topic and its
   review number `(#n)`.
4. **Act on the gaps**: if several days have >4 topics, either start earlier, lower
   `--max-reviews`, or split the list; if weak topics end before the exam, add a final
   pass by raising `--max-reviews` or adding a review day manually.
5. **Re-score after each session**: update mastery in the CSV and regenerate; a topic
   that moved from 1 to 3 stops nagging every day.

## Expected output

```
2027-01-01  derivatives (#1), integrals (#1), limits (#1)
2027-01-02  derivatives (#2)
2027-01-04  derivatives (#3)
2027-01-05  integrals (#2)
2027-01-08  derivatives (#4)
7 reviews across 5 days
```

## Worked example

`examples/topics.csv` has derivatives (mastery 1), integrals (3), limits (5), start
2027-01-01, exam 2027-01-10:

```bash
$ python3 scripts/review_schedule.py examples/topics.csv --exam 2027-01-10 --start 2027-01-01
2027-01-01  derivatives (#1), integrals (#1), limits (#1)
2027-01-02  derivatives (#2)
2027-01-04  derivatives (#3)
2027-01-05  integrals (#2)
2027-01-08  derivatives (#4)
7 reviews across 5 days
```

Derivatives (weak) reviews every 1 → 2 → 4 days; integrals (medium) every 4 → 8 days;
limits (strong) starts at 10 days, which lands past the exam, so it gets one review.

## Failure cases

- **Exam before start date**: exits 2; fix the dates. Midnight boundary — `--exam`
  itself is included.
- **Start too late**: e.g. 2 days before the exam with 10 topics; the plan collapses to
  2 cram days. The tool does not judge feasibility — look at reviews-per-day and start
  earlier or cut the list.
- **Mastery self-scoring is optimistic**: scoring everything 4–5 skips the early
  repetitions that spacing relies on. Score by what you can do without notes.
- **Topics too broad**: "calculus" gets one review slot and hides the actual weak
  subtopic. Use one row per chapter/skill.
- **No weekends/blackout days**: the plan schedules every calendar day. Skip a day by
  shifting the following sessions or accept the missed review; intervals are generous
  enough that one slip is minor.
- **Fixed doubling intervals**: this is a heuristic, not SM-2. For recall-optimized
  scheduling, feed each topic into a flashcard app.

## Verify

```bash
python3 scripts/review_schedule.py --self-test
```

Asserts the spacing sequence for mastery 1 (days 0, 1, 3, doubling) and mastery 3
(day 4), that a mastery-5 topic's second review is past a 10-day exam horizon and is
dropped, rendering includes dates and a summary, and exam before start raises.
