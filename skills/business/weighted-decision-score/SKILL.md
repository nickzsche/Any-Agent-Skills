---
name: weighted-decision-score
description: Use when choosing between a few options such as vendors, laptops, job offers or apartment candidates against several criteria with different importance, and you need a transparent weighted ranking rather than a gut call.
---

# Weighted Decision Score

A weighted scoring matrix: score each option 1–5 per criterion, multiply by the
criterion's weight, sum and rank. The value is in writing the criteria and weights down
before scoring, so the choice can be explained and re-run when a number changes.

## When to use

- Picking a vendor, a laptop, a car or an apartment from a shortlist.
- Deciding between job offers with salary, commute, growth and team.
- Choosing a library or framework against performance, docs and maintenance.
- Documenting a decision so stakeholders can challenge the weights, not the conclusion.

Not for: many options (score the top five), unknown criteria (brainstorm first), or
when one criterion is a hard veto (apply the veto before scoring).

## Inputs

- `--options`: comma-separated names.
- `--weights`: comma-separated `criterion=weight`. Weights are relative; 3,2,1 equals 30,20,10.
- `--scores`: one argument per option, `Name:criterion=score,...`, scores 1–5 with 5 best.
  Every option needs a score for every criterion.

## Steps

1. **List the criteria** that actually matter, and assign weights that reflect trade-offs
   (a criterion you would never trade away gets the highest weight).
2. **Score each option** 1–5 per criterion, using data where you have it.
3. **Run**:

   ```bash
   python3 scripts/weighted_score.py --options "Vendor A,Vendor B,Vendor C" --weights "price=3,speed=2,support=1" \
       --scores "Vendor A:price=2,speed=5,support=4" "Vendor B:price=5,speed=3,support=2" "Vendor C:price=4,speed=4,support=5"
   ```

4. **Read the ranking and the totals**: a gap under ~0.3 is a tie; break it with a
   criterion you under-weighted.
5. **Stress the weights**: double the top weight and rerun. If the winner flips, the
   decision hinges on that weight — discuss it explicitly.

## Expected output

```
Rank  Option      Total     price     speed   support  (raw scores 1-5)
   1  Vendor C     4.17         4         4         5
   2  Vendor B     3.83         5         3         2
   3  Vendor A     3.33         2         5         4
Weights: price=3, speed=2, support=1
```

Exit status: 0 on success, 2 on invalid input (missing criterion for an option, score
outside 1–5, weights that sum to zero or less, malformed key=value).

## Worked example

Three vendors scored on price (weight 3), speed (2) and support (1):

```bash
$ python3 scripts/weighted_score.py --options "Vendor A,Vendor B,Vendor C" --weights "price=3,speed=2,support=1" \
     --scores "Vendor A:price=2,speed=5,support=4" "Vendor B:price=5,speed=3,support=2" "Vendor C:price=4,speed=4,support=5"
Rank  Option      Total     price     speed   support  (raw scores 1-5)
   1  Vendor C     4.17         4         4         5
   2  Vendor B     3.83         5         3         2
   3  Vendor A     3.33         2         5         4
Weights: price=3, speed=2, support=1
```

Vendor C wins at 4.17: (4×3 + 4×2 + 5×1) / 6. Rerun with `--weights "price=6,speed=2,support=1"`
and B takes the lead — the decision depends on how much price matters.

## Failure cases

- **Scoring the favorite first**: anchoring inflates its scores; score the neutral
  option first or score per criterion across all options.
- **Weights that sum to zero**: rejected with exit 2.
- **Missing criterion**: an option without a score for every criterion is rejected rather
  than silently treated as zero.
- **Too many criteria**: above seven the weights stop meaning anything; merge or drop.
- **Hard constraints ignored**: a vendor that cannot meet a compliance requirement should
  be removed before scoring, not given a 1.

## Verify

```bash
python3 scripts/weighted_score.py --self-test
```

Asserts the worked example's order C, B, A with totals 25/6, 23/6 and 20/6, and that a
missing criterion, a zero weight sum and a score of 9 each raise.
