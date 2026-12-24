---
name: inter-rater-kappa
description: Use when two people rated the same items and you need agreement beyond raw percentage.
---

# Inter-Rater Kappa

Cohen's kappa for two raters who labelled the same items: raw agreement,
chance-corrected kappa and the confusion matrix. Two raters who each say
"yes" 95 % of the time agree ~90 % by luck; kappa removes that. It does not
do weighted kappa, more than two raters (Fleiss) or continuous scores.

## When to use

- Two teachers graded the same 40 essays yes/no on "meets rubric" — do they
  agree enough to trust one grader?
- Two annotators labelled support tickets by category before training a
  classifier on the labels.
- Checking a new reviewer against a reference rater.

Not for: ordinal scales where "off by one" is not as bad as "off by three"
(use weighted kappa), or three or more raters (use Fleiss' kappa).

## Inputs

- `--rater-a` and `--rater-b`: text files with one label per line, same
  order, blank lines ignored.
- `--labels` optional comma-separated list of allowed labels; any other value
  raises an error (catches typos like `Yes` vs `yes`).
- `--json` for machine-readable output including the full matrix.

## Steps

1. Put each rater's labels in a file, one per line, in the same item order.
2. Run the script with `--labels` set to the exact allowed values.
3. Read kappa first: < 0.20 poor, 0.21–0.40 fair, 0.41–0.60 moderate,
   0.61–0.80 substantial, > 0.80 almost perfect (Landis & Koch).
4. Look at the confusion matrix to see *where* they disagree; a low kappa
   driven by one category usually means the rubric wording is ambiguous for
   that category, not that the raters are careless.
5. Fix the rubric, re-rate a sample of the disagreements, re-run.

## Expected output

Number of items, raw agreement, kappa and the confusion matrix.

## Worked example

```bash
$ python3 scripts/kappa.py --rater-a examples/rater_a.txt --rater-b examples/rater_b.txt
Items rated       10
Raw agreement     70.0%
Cohen's kappa     0.400
Confusion matrix (rows = rater A, cols = rater B)
            no     yes
    no       4       1
   yes       2       3
```

Raw agreement of 70 % sounds acceptable, but kappa 0.40 is only at the top
of the fair band: the raters agree on four "no" and three "yes" items and
split the remaining three (two where only A says "yes", one where only B
does). With so few items the estimate is rough; rate at least 30 items before
drawing conclusions.

## Failure cases

- **One rater used a single label for everything** gives kappa 0 by
  construction (there is no variance to agree with); the script reports 0
  instead of dividing by zero.
- **Different item counts** in the two files raise
  `raters rated different item counts`.
- **Labels differing in case or whitespace** (`Yes` vs `yes`) are treated as
  different labels unless `--labels` is set, which then raises.
- **Very small samples**: with 5 items one disagreement moves kappa by 0.2;
  do not interpret kappa under ~30 items.

## Verify

```bash
python3 scripts/kappa.py --self-test
```

Checks perfect agreement gives 1.0, a one-label rater gives 0.0, chance-level
agreement gives ~0, a partial-agreement case lands in (0, 1), and mismatched
lengths raise.
