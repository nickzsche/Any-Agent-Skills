---
name: survey-sample-size
description: Use when a survey needs a defensible sample size from a confidence level, margin and expected rate.
---

# Survey Sample Size

Computes how many respondents a proportion survey needs, with the standard
Cochran formula and an optional finite-population correction. It sizes the
sample only — it does not write the questionnaire or analyse results.

## When to use

- A stakeholder asks "how many people do we need to survey?" and the answer must
  survive a methods review.
- You have a finite list (customers, employees, members) and want to know how
  much the population size reduces the required sample.
- Checking whether an existing survey of N people can support a ±5% claim.
- Sizing a poll for a target subgroup before fielding.

Not for: comparing two proportions or means (use a power calculation instead),
cluster or stratified designs, or non-response weighting. The formula assumes a
simple random sample.

## Inputs

- Confidence level: 90, 95 (default) or 99.
- Margin of error in percentage points (default 5).
- Expected rate in percent (default 50, the most conservative).
- Population size, optional. Omit for an unlimited population.

## Steps

1. Pick the confidence level the audience expects; 95% is the usual default.
2. Choose the margin in points — 5 for broad market work, 3 for tighter claims.
3. Leave `--proportion 50` unless prior data justifies another rate; 50%
   maximises the required sample and is the safe assumption.
4. Pass `--population N` when sampling without replacement from a known list of
   size N.
5. Round the printed `sample needed` up and add your expected non-response on
   top (this tool does not model attrition).

## Expected output

Plain text summary: confidence, margin, expected rate, population, and the
sample needed. With `--json` the same numbers come back as a JSON object
(`sample`, `uncorrected`, inputs).

## Worked example

```bash
$ python3 scripts/sample_size.py --confidence 95 --margin 5 --population 1000
Survey sample size
confidence      95%
margin of error +/-5%
expected rate   50%
population      1,000
sample needed   278 (uncorrected 385)
```

The uncorrected sample is 385. Because the list has only 1,000 members, the
finite-population correction brings the requirement down to 278.

## Failure cases

- **Margin passed as 5 instead of 0.05** is handled at the CLI: `--margin` is in
  percent, so 5 means ±5%. Using the Python function directly expects a
  fraction (0.05).
- **Population smaller than the computed sample**: the correction approaches
  the population size; for very small N the whole list may be needed. Censusing
  a list of 60 is usually cheaper than sampling it.
- **Expected rate far from 50%**: a rate of 5% needs a much smaller sample for
  the same absolute margin (504 at 95%/±2%), but if you care about relative
  error around a rare rate, recompute with that rate.
- **Design effects**: stratified or clustered samples invalidate the simple
  formula — multiply by the design effect first.
- Confidence values other than 90/95/99 are rejected with exit code 2.

## Verify

```bash
python3 scripts/sample_size.py --self-test
```

The self-test checks the known values (95%/±5% → 385, with N=1000 → 278,
90% → 271, 99% → 664, ±3% → 1068, p=80% → 246) and that an invalid margin is
rejected. Run `python3 scripts/sample_size.py --json` and confirm `sample`
matches the printed number.
