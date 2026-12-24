---
name: final-grade-needed
description: Use when a student asks what score they need on the final exam or last assignment to reach a target course grade.
---

# Final Grade Needed

Given the weighted grade earned so far, the weight of the remaining ungraded
work, and one or more target grades, computes the minimum score needed on the
remaining work and flags targets that are impossible or already secured. It
assumes the remaining work is the only thing left to be graded and uses simple
weighted averaging — it does not model dropped-lowest grades, curving or
extra credit.

## When to use

- "What do I need on the final to get a B / keep my scholarship?"
- Deciding whether to spend study time on this course or another one.
- Advising several students quickly with the same syllabus weights.

## Inputs

- `--current`: weighted percentage earned so far (from the gradebook's
  "current grade", not the raw points total).
- `--remaining-weight`: percentage of the course grade still ungraded.
- `--target`: desired overall percentage, repeatable for several grades.
- Optional `--json`.

## Steps

1. Read the syllabus weighting and find the percent still ungraded (e.g. final
   exam 30% + one paper 10% → 40).
2. Get the current weighted grade from the gradebook; if only raw points are
   available, compute per-category percentages first and weight them.
3. Convert letter-grade cutoffs to percentages (e.g. A 90, B 80) and pass each
   as `--target`.
4. Run `python3 scripts/final_grade.py --current C --remaining-weight W --target T ...`.
5. Tell the student the needed score for each target; for IMPOSSIBLE targets
   give the best achievable grade (current with 100% on the rest) instead.

## Expected output

One row per target: target grade, minimum score needed on the remaining work,
and POSSIBLE / IMPOSSIBLE / ALREADY SECURE.

## Worked example

```bash
$ python3 scripts/final_grade.py --current 78 --remaining-weight 40 --target 80 --target 85 --target 90
  target   needed   status
      80%    83.0%   POSSIBLE
      85%    95.5%   POSSIBLE
      90%   100.0%   IMPOSSIBLE
```

With 78% over the first 60% of the course, an 80 needs 83% on the rest, an 85
needs 95.5%, and a 90 is out of reach (it would need 108%). The best possible
final grade is 86.8%.

## Failure cases

- **Current grade is a raw points total, not weighted**: a student with 180/200
  points but no homework submitted yet looks like 90% and gets a falsely
  optimistic answer. Always use the weighted figure.
- **Remaining weight includes work that will be dropped**: the needed score is
  then overstated; subtract the dropped-category weight first.

## Verify

`python3 scripts/final_grade.py --self-test` prints `final_grade: self-test passed`.
