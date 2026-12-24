---
name: item-difficulty-discrimination
description: Use when a multiple-choice or true/false item's pass rate and discrimination need checking before reuse.
---

# Item Difficulty & Discrimination

Computes the difficulty index p (share of students who got the item right)
and the point-biserial correlation between getting the item right and total
test score. Flags items that are too easy, too hard, or that weak students
answer better than strong students (a sign of a wrong key or a trick
question). It does not run IRT, DIF, or distractor analysis.

## When to use

- Reviewing a quiz after the first sitting to decide which items to keep.
- A test has one question almost everyone missed — is it too hard or broken?
- Standardising a question bank before reusing items next term.

Not for: partial-credit items, essay grading, or adaptive testing.

## Inputs

- `--csv` with header `student,correct,total`: one row per student, `correct`
  is 1 or 0 for this item, `total` is the student's whole-test score.
- Optional `--json`.

## Steps

1. Export per-student results for one item along with each student's total.
2. Run the script; read `difficulty p` and `point-biserial`.
3. Rule of thumb: keep p between 0.20 and 0.95 and discrimination ≥ 0.10.
4. A negative discrimination means high scorers miss it — re-check the
   answer key or rewrite the stem; do not just drop the item.
5. Repeat per item; an item's p depends on this cohort, not on the item alone.

## Expected output

n, difficulty p, point-biserial, and a one-line verdict with flags.

## Worked example

```bash
$ python3 scripts/item_stats.py --csv examples/items.csv
Item analysis (10 students)
difficulty p          0.50
point-biserial        0.83
verdict               looks fine
```

Half the students answered correctly and the correlation with total score is
strong, so this item separates weak and strong students as intended. A p of
0.98 with discrimination near zero would mean the item is too easy to tell
anything.

## Failure cases

- **Fewer than two students** raises `ValueError`; the correlation is
  undefined.
- **`correct` not 0/1** raises `ValueError`.
- **Everyone right or everyone wrong** gives p = 1 or 0 and a discrimination
  of 0 by convention; flagged as too easy/hard.
- **All totals equal** makes the correlation undefined; reported as 0.
- **Totals include the item itself** inflate the correlation slightly; for
  short tests subtract the item from the total before exporting.

## Verify

```bash
python3 scripts/item_stats.py --self-test
```

Checks p = 0.5 and the hand-computed point-biserial on a 10-student set, a
negative-discrimination case, the all-correct edge case, and rejection of
too-short or malformed input.
