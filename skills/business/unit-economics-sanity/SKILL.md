---
name: unit-economics-sanity
description: Use when someone quotes LTV, CAC, payback or LTV:CAC and you need to check the arithmetic and the assumptions behind it. Computes the three numbers from first principles and flags the input combinations that make them meaningless.
---

# Unit Economics Sanity Check

LTV, CAC payback and LTV:CAC are three divisions and one multiply — the value is in the
assumptions, not the math. This skill forces the inputs out in the open and returns the
numbers with a verdict per metric.

## When to use

- A pitch deck, board update or founder claims "LTV:CAC is 5x" and you want the real figure.
- Deciding whether a channel can be scaled: payback length vs cash available.
- Post-pricing-change check: does the new price still work with the same churn?
- Comparing two segments (compute both, put them side by side).

Not for: cohort retention curves, blended metrics across segments, or projections with
non-constant churn. If churn changes monthly, model the cohort — these formulas assume a
steady state.

## Inputs

- `--arpu` monthly revenue per customer (or `--price` for a monthly plan), in one currency.
- `--margin` gross margin as a fraction (0.8 = 80%).
- `--churn` monthly logo churn as a fraction (0.05 = 5%/month).
- `--cac` fully-loaded acquisition cost per customer (include sales salary and ad spend).
- Optional: `--min-payback` (default 12 months), `--min-ratio` (default 3.0).

## Steps

1. Gather the four inputs. Rule of thumb: use *gross* margin, not contribution margin, and
   use fully-loaded CAC, otherwise every number flatters you.
2. Run:

   ```bash
   python3 scripts/unit_econ.py --arpu 100 --margin 0.8 --churn 0.05 --cac 1200
   ```

3. Read the verdicts. Anything under the thresholds is a scaling decision, not a math
   problem: the usual fix is price (raise ARPU), or retention (cut churn), or expectations
   (accept a longer payback), and only rarely a cheaper channel.
4. Sanity-check the churn input: LTV = ARPU×margin/churn explodes as churn approaches zero.
   Compare the implied average customer lifetime (`1/churn` months) with your actual
   observed survival curve before believing it.
5. Re-run with the segment that actually pays (e.g. only annual pre-pay) rather than the
   blended average.

## Expected output

```
ARPU            100.00 /month
gross margin      80.0%
churn              5.0% /month  (implied lifetime 20.0 months)
CAC             1200.00

gross profit/mo   80.00
LTV             1600.00  -> LTV:CAC 1.33x  FAIL (min 3.00)
payback            15.0 months  FAIL (max 12)
verdict: unit economics do not clear the stated thresholds
```

Exit code 0 if both thresholds pass, 1 otherwise.

## Worked example

`--arpu 100 --margin 0.8 --churn 0.05 --cac 1200` gives gross profit 80/month, LTV 1600,
payback 15 months, LTV:CAC 1.33x — both fail. Raise the price to 160 keeping churn flat:
gross profit 128/month, LTV 2560, payback 9.4 months, ratio 2.13x — payback passes, ratio
still short, which is the honest answer: price alone does not fix a 5% monthly churn.

## Failure cases

- **Churn near zero** makes LTV unbounded; the script prints a warning when churn < 1%/month
  and refuses to show a ratio above 50x as meaningful.
- **Churn measured on annual contracts** must be converted to monthly equivalent
  (≈ 1-(1-annual)^(1/12)); passing annual churn as if monthly overstates LTV by ~12x. The
  script warns when churn < 0.9% but ARPU is monthly — check your units.
- **CAC excluding salaries** or **ARPU net of the wrong costs** produce numbers that pass on
  paper and fail in cash. State what is included in the report.
- **Mixed currencies** are not converted; pass one currency.
- This is not revenue forecasting. Multiplying LTV by "customers we will acquire" is how
  decks lose credibility.

## Verify

```bash
python3 scripts/unit_econ.py --self-test
```

Asserts LTV = 1600, payback = 15.0, ratio = 1.33 for the worked example; that a passing
case returns exit 0; and that near-zero churn triggers the warning instead of a huge ratio.
