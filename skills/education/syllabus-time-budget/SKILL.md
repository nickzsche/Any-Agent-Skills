---
name: syllabus-time-budget
description: Use when a course syllabus needs a realistic weekly study-hour estimate.
---

# Syllabus Time Budget

Estimates the total and weekly hours a course implies from its credit hours,
using contact-hour conventions per credit system and an outside-study
multiplier. It does not schedule the hours or know your other commitments —
it produces the number you compare against a 40-hour week.

## When to use

- Writing the "expected workload" line for a syllabus.
- Advising a student on whether 5 courses in a term is realistic.
- Comparing a semester vs quarter-system syllabus for the same material.

Not for: lab-hour surcharges (add them to `--credits`), asynchronous
self-paced courses, or attendance requirements.

## Inputs

- `--credits` credit hours for one course.
- `--weeks` term length in weeks.
- `--study-per-credit` outside hours per credit per term (default 2; the
  common US rule is 2 outside hours per contact hour).
- `--courses` number of parallel courses (default 1).
- `--system` `semester` (15 contact h/credit), `quarter` (10) or `ects` (28).
- Optional `--json`.

## Steps

1. Take the credit value from the registrar, not the syllabus headline.
2. Run with the number of courses the student actually takes.
3. Compare `weekly load` to a sustainable budget (roughly 40–50 h/week
   including class time for a full-time load).
4. If over, drop a course or pick a lighter section before the add/drop
   deadline.

## Expected output

Contact hours, outside hours, total hours per course, total across courses,
weekly load and the outside-class portion of it.

## Worked example

```bash
$ python3 scripts/syllabus_load.py --credits 3 --weeks 15 --courses 4
Syllabus load (semester, 3 credits, 4 course(s))
contact hours     45 per course
outside hours     6 per course
total hours       204
weekly load       13.6 h/week
  of which outside class 1.6 h/week
```

Four 3-credit semester courses are 13.6 hours a week including class — well
under a full-time budget, which is why the default `study-per-credit 2` is
optimistic. Re-run with `--study-per-credit 4` for a realistic estimate.

## Failure cases

- **study-per-credit 2 is low** for quantitative courses; 3–4 is common.
- **Zero or negative credits/weeks** raises `ValueError`.
- **ECTS credits** are not US credits: a 6-ECTS course is roughly 168 contact
  hours in this model. Do not mix systems within one calculation.
- **Lab credits** often carry more contact hours than lectures; add a lab as
  its own course with more credits.

## Verify

```bash
python3 scripts/syllabus_load.py --self-test
```

Checks a 3-credit semester course → 45 contact + 6 outside = 51 total, four
courses → 204 total and 13.6 h/week, a quarter-system variant, an ECTS
variant, and rejection of zero credits.
