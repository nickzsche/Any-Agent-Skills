---
name: rubric-grader-reconcile
description: Use when two or more graders scored the same students on a rubric and you need per-student means, grader spread, and a bias-adjusted score before releasing grades.
---

# Rubric Grader Reconcile

Takes rubric scores from several graders for the same students and reports each student's mean,
how far apart the graders were, and a score adjusted for each grader's overall harshness or
leniency. Flags students whose graders disagree by a full point or more.

## When to use

- Double-marked essays or projects where graders worked independently.
- Moderation meetings: find the students to discuss first.
- Checking whether one grader is systematically harsher before scaling grades.

Not for: single-grader marking, rubric design, or converting scores to letter grades.

## Inputs

- `--scores`: `name:g1c1,g1c2,...,g2c1,...;name2:...`. Each student has `graders × criteria`
  numbers in order, grader by grader.
- `--graders`: number of graders, default 2.
- `--criteria`: number of rubric criteria, default 3.
- `--max`: maximum score per criterion, default 5, used only to validate the range.

## Steps

1. **Collect** each grader's scores per student in the same criterion order.
2. **Run**:

   ```bash
   python3 scripts/rubric_grader_reconcile.py --scores "ada:4,4,4,3,3,3;bob:2,2,2,1,1,1" --graders 2 --criteria 3
   ```

3. **Discuss** flagged students; use the adjusted column when one grader is consistently harsher.

## Expected output

```
student            mean   spread  adjusted
ada                 3.5        1       3.5
bob                 1.5        1       1.5
FLAG: ada spread 1 >= 1.0, consider a third grader
```

Exit status: 0 on success, 2 on bad input.

## Worked example

```bash
$ python3 scripts/rubric_grader_reconcile.py --scores "ada:4,4,4,3,3,3;bob:2,2,2,1,1,1" --graders 2 --criteria 3
student            mean   spread  adjusted
ada                 3.5        1       3.5
bob                 1.5        1       1.5
FLAG: ada spread 1 >= 1.0, consider a third grader
$ echo $?
0
```

Grader 2 gave everyone one point less. The adjustment cancels that bias, so the adjusted
column equals the raw mean; the spread still shows the graders disagreed by a full point.

## Failure cases

- **Grader bias is cancelled only when it is uniform**: a grader harsh on one criterion and
  lenient on another leaves a residual in the adjusted score.
- **Spread flag ties**: with equal spreads the first student in input order is named.
- **Wrong score count**: three scores per student with `--criteria 3` and `--graders 2` → exit 2.
- **Out of range**: a 6 with `--max 5` → exit 2.

## Verify

```bash
python3 scripts/rubric_grader_reconcile.py --self-test
```

Asserts the worked example, the bias cancellation, correct parsing of two graders, and
rejection of malformed input.
