---
name: grade-curve-compare
description: Use when a class's raw exam scores need to be compared under different curves and you want the resulting letter-grade distribution side by side.
---

# Grade Curve Compare

Before announcing a curve, compare what it does: mean, median, spread and the letter
distribution (A/B/C/D/F at 90/80/70/60) under raw, linear-shift, square-root and
z-score (T-score) curves. Same students, four outcomes, one table — so the choice is
made on the distribution, not a gut feeling.

## When to use

- Deciding whether to curve an exam and which curve is fairer.
- Explaining to a class why a curve moved their grade (or did not).
- Estimating how many students pass before posting results.
- Checking that a curve does not inflate everyone to A, or crush the top end.
- Comparing a hard exam with a previous term's easier one.

Not for: weighting multiple assessments (compute the total first), dropping lowest
scores, item analysis (per-question), or official transcripts — letter cutoffs are the
common default and configurable only by editing the table.

## Inputs

- CSV with `student` and `score` (raw points; other columns ignored).
- `--max N` — maximum raw score (default 100). Scores outside `0..max` exit 2.

## Curves applied

| Name | Formula |
|------|---------|
| `raw` | `score / max × 100` |
| `linear` | raw percentage plus a constant so the top score becomes 100 (capped at 100) |
| `sqrt` | `100 × sqrt(score / max)` |
| `zscore` | `50 + 10 × (pct − mean) / population_sd`, clipped to 0..100 (T-score) |

## Steps

1. **Prepare the CSV**: one row per student, raw score in points (not pre-scaled).
2. **Run the comparison**:

   ```bash
   python3 scripts/grade_curve_compare.py scores.csv --max 100
   ```

3. **Read the table**: each row is a curve, columns are mean, median, standard
   deviation, min, max and the A/B/C/D/F counts. The `raw` row is what students got
   before any curve.
4. **Choose** based on intent:
   - `linear` lifts everyone equally, preserves ranking and gaps; it also lifts the
     bottom (no one fails only if the shift clears 60).
   - `sqrt` compresses the top and rewards low scores more, lowering the spread.
   - `zscore` forces mean 50 and sd 10 regardless of difficulty, but its letter
     counts depend only on who is above/below average — a weak class can still have
     mostly F's.
5. **Re-run with `--max 50`** if the exam was scored out of 50; using 100 halves every
   percentage.

## Expected output

```
curve      mean median    sd    min   max  A   B   C   D   F
raw        70.2   70.5  16.3   42.0  94.0   1   2   1   2   2
linear     76.2   76.5  16.3   48.0 100.0   2   1   2   2   1
sqrt       83.2   84.0  10.0   64.8  97.0   3   2   2   1   0
zscore     50.0   50.2  10.0   32.7  64.6   0   0   0   2   6
8 students, percentage scale with letter cutoffs 90/80/70/60
```

Exit status: 0 on success, 2 on missing columns, non-numeric scores, scores outside
`0..max` or a non-positive `--max`.

## Worked example

`examples/scores.csv` holds eight raw scores (42..94) out of 100:

```bash
$ python3 scripts/grade_curve_compare.py examples/scores.csv
curve      mean median    sd    min   max  A   B   C   D   F
raw        70.2   70.5  16.3   42.0  94.0   1   2   1   2   2
linear     76.2   76.5  16.3   48.0 100.0   2   1   2   2   1
sqrt       83.2   84.0  10.0   64.8  97.0   3   2   2   1   0
zscore     50.0   50.2  10.0   32.7  64.6   0   0   0   2   6
8 students, percentage scale with letter cutoffs 90/80/70/60
```

The linear shift of +6 raises the mean to 76.2 and cuts F from 2 to 1. The sqrt curve
lifts everyone but compresses the spread (sd 16.3 → 10.0), while the z-score curve
lowers the raw top (94 → 64.6) because it re-centers on 50 — it produces six F's for
this small class, which is a reason to think twice before using it for sectioning.

## Failure cases

- **Small classes**: population sd and z-scores are unstable with fewer than ~10
  students; one outlier moves the whole curve.
- **Scores above `--max`** exit 2; pass the real maximum (e.g. 50 or 120).
- **Ties**: identical raw scores stay identical under every curve; fine for grading,
  but letter buckets may bunch at a cutoff (89.9 vs 90).
- **Missing scores**: a blank cell is an error (exit 2), not zero — fill it in.
- **Z-score clipping**: low performers hit 0 and high performers hit 100; clipping is
  silent in the table but inflates the count at the extremes.
- **Rounding**: the table prints one decimal; exact cutoffs are computed on unrounded
  values, so a 69.96 can display 70.0 yet count as D. Compute again with the exact
  score if a border case matters.

## Verify

```bash
python3 scripts/grade_curve_compare.py --self-test
```

Asserts raw mean/median/sd and letter counts, linear top = 100 and mean shift, sqrt and
z-score formulas, `--max` scaling, flat-score z-score behavior, rendered header and
row counts, and rejection of out-of-range/non-numeric scores and zero max.
