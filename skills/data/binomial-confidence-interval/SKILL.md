---
name: binomial-confidence-interval
description: Use when a proportion from a survey, A/B test or pass-rate sample needs a confidence interval.
---

# Binomial Confidence Interval

Computes the Wilson score interval for a proportion (successes out of trials).
Unlike the textbook "p ± 1.96·√(p(1−p)/n)" normal approximation, it behaves for
small samples, 0 % or 100 % results and skewed rates. It does not do
significance testing, sample-size planning or multi-variant comparisons.

## When to use

- "87 of 200 respondents said yes" → what is the true yes-rate range?
- A test suite passes 0 of 50 runs — is the pass rate really zero?
- Comparing a small-n conversion rate against a claimed baseline.

Not for: continuous metrics (use a t-interval), rates per unit time (Poisson),
or choosing between more than two groups.

## Inputs

- `--successes` integer count of "yes" outcomes.
- `--trials` integer total sample size.
- `--confidence` level, default `0.95` (0 < c < 1).
- Optional `--json` for machine-readable output.

## Steps

1. Count successes and trials; make sure one trial = one independent observation.
2. Run the script with those two numbers (and a confidence level if not 95 %).
3. Report the interval, not the point estimate: "43.5 % (95 % CI 36.8–50.4 %)".
4. If two intervals barely overlap, do not claim a difference — run a proper
   two-proportion test instead.

## Expected output

Point estimate, the Wilson interval bounds and the one-sided margin of error,
in percent.

## Worked example

```bash
$ python3 scripts/binom_ci.py --successes 87 --trials 200
Proportion estimate (95% Wilson interval)
successes        87 / 200
point estimate   43.5%
interval         36.8% – 50.4%
margin of error  ±6.9% (upper side)
```

87 yes answers out of 200 means the true rate is plausibly anywhere from
36.8 % to 50.4 %; quoting only "43.5 %" hides that range. With 0 successes in
50 trials the upper bound is 7.1 %, so "zero failures in 50 tries" does not
prove a process is failure-free.

## Failure cases

- **Normal approximation on small or skewed samples**: `p ± z·σ` gives a
  negative lower bound for 0/50 and is too narrow near 0 and 1. The Wilson
  interval stays inside [0, 1].
- **`--successes` greater than `--trials`** or negative counts raise
  `ValueError`.
- **`--confidence` outside (0, 1)** raises `ValueError`.
- **z is computed with the Abramowitz–Stegun inverse-normal approximation**
  (≈1.9604 at 95 % instead of 1.9600); bounds differ from libraries in the
  fourth decimal, which is far below sampling noise.
- **Non-independent trials** (same user answering twice, clustered batches)
  make the interval too narrow regardless of method.

## Verify

```bash
python3 scripts/binom_ci.py --self-test
```

Checks the 87/200 bounds (0.3681–0.5043), a non-zero upper bound for 0/50,
the symmetric 50/100 case against the closed-form Wilson expression, and
rejection of invalid inputs.
