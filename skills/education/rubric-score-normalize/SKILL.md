---
name: rubric-score-normalize
description: Use when combining weighted rubric criteria into a normalized total score and grade.
---

# Rubric Score Normalize

Reads a CSV of rubric criteria (each with a weight, a max point value, and a
raw score), converts each criterion to a percentage of its own max, combines
them weighted, and maps the total to a letter band. Handles criteria with
different max points (e.g. one out of 10, one out of 5) and weights that do
not sum to 100.

## When to use

- Grading a capstone, exam, or assignment with a weighted multi-criterion rubric.
- Two graders used different point scales and you need a comparable total.
- Checking a spreadsheet total where criteria had different maxima.
- Designing a rubric: sanity-check how a few sample scores land on the bands.

Not for: curving scores across a cohort (use grade-curve-compare), weighting
students' overall course grades, or auto-grading free text.

## Inputs

- CSV file with header `criterion,weight,max_points,score`. Weight can be any
  positive number (normalized by the sum); `max_points` > 0; `0 <= score <=
  max_points`.
- Optional `--bands "90:A,80:B,70:C,60:D"` (default); anything below the lowest
  threshold is `F`.

## Steps

1. Build the CSV — one row per criterion, scores as awarded.
2. Run `python3 scripts/rubric_score.py scores.csv`.
3. Check each row's `pct` and `weighted` columns; if a total looks off, the
   `weight` shown is normalized share (so unequal weights are visible).
4. Adjust `--bands` if the grading scale differs.
5. Invalid rows fail loudly with the row number — fix and re-run; exit code
   stays 0 only on success.

## Expected output

A fixed-width table: criterion, normalized weight %, score/max, percent, and
weighted contribution (`pct × weight`), followed by a blank line and
`total            <x>/100  grade <G>`. Exit 1 on malformed input with the
error on stderr.

## Worked example

`examples/scores.csv`:

```bash
$ python3 scripts/rubric_score.py examples/scores.csv
criterion          weight   score     pct  weighted
accuracy            40.0%   8/10    80.0%    3200.0
clarity             30.0%   9/10    90.0%    2700.0
speed               30.0%   6/10    60.0%    1800.0

total            77.0/100  grade C
```

Note `weighted` is on a 0–100×weight scale (sum 7700, divided by weight sum 100
= 77.0); the printout's total is already normalized. If the weights were 4, 3,
3 instead of 40, 30, 30 the same 77.0 results.

## Failure cases

- **Max points differ**: a 9/10 criterion and a 4/5 criterion are normalised to
  90 % and 80 % before weighting — do not add raw points.
- **Weights don't sum to 100**: accepted; the total is divided by the weight
  sum, so `1,1` weights on 100 % and 0 % yield 50.0. Zero or negative sum is
  rejected.
- **Score out of range**: `score > max_points` (e.g. 11/10 with bonus points)
  is rejected rather than clamped; raise `max_points` to allow a bonus.
- **Non-numeric cells**: reported as `row N: non-numeric value`; the row number
  is the CSV line including the header.
- **Missing columns**: `missing columns: [...]` and exit 1.
- **Bands must be descending thresholds**; equal or unsorted thresholds are
  sorted by the script (highest first), so the first matching band wins.

## Verify

```bash
python3 scripts/rubric_score.py --self-test
```

Asserts the 77.0 total for the sample rubric, band boundaries (90→A, 89.99→B,
45→F), weight-sum normalization with equal weights, and rejection of
max_points=0, score above max, non-numeric score, and a missing column.
