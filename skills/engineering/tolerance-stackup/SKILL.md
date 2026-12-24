---
name: tolerance-stackup
description: Use when mechanical or electrical dimensions must be checked against a spec and worst-case reasoning is too pessimistic or too optimistic. Computes worst-case and statistical (RSS) tolerance stack-ups from a dimension list and reports which one clears the spec limits.
---

# Tolerance Stack-Up

A dimension chain fails at the ends, not at the mean. This skill takes the dimensions
(nominal ± tolerance), computes the worst-case envelope and the statistical root-sum-square
(RSS) envelope, and tells you whether the assembly spec holds — and which model you are
allowed to believe.

## When to use

- Assembly, PCB or sheet-metal dimension chains that must fit a gap or limit.
- A drawing says `±0.1` on six parts and you need the total envelope.
- Deciding whether a cheap part tolerance increase breaks the function.
- Electrical analog: resistor/voltage divider worst-case vs RSS error budgets.

Not for: datum-reference stack-ups with geometric dimensioning & tolerancing (position,
profile), or temperature-dependent expansion that must be modelled as a separate term.

## Inputs

- A CSV with columns `name,nominal,tol` (symmetric tolerance), or `name,nominal,plus,minus`
  for asymmetric tolerances. Blank lines and `#` comments are ignored.
- Spec limits: `--min` and/or `--max` for the stack result.
- Optional: `--sigma 3` for the statistical yield assumption, `--sim N` for a Monte-Carlo check.

## Steps

1. Write the dimension list as CSV (see `examples/stack.csv`).
2. Run the analysis with the spec limits:

   ```bash
   python3 scripts/tol_stack.py examples/stack.csv --min 37.5 --max 38.5
   ```

3. Read both envelopes:
   - **worst-case** — every part at its extreme. If this fails and the design must be
     guaranteed by inspection, the design is not robust; no statistics will save it.
   - **RSS** — statistically likely envelope at the chosen sigma. Only defensible when the
     dimensions are independent, roughly centered, and production comes from a capable
     process (Cpk ≥ 1.33). State that assumption in the report.
4. Fix the largest contributors first: the per-part contribution column shows which
   tolerance dominates, so tighten that one (or reduce the number of parts in the chain).
5. If `--sim` is used, confirm the simulation agrees with the analytic RSS within a
   reasonable margin; a big disagreement means the distribution assumption is off.

## Expected output

```
part             nominal          tol  contrib%
plate             10.000         ±0.1     7.0%
bracket           20.000         ±0.2    28.1%
spacer             5.000        ±0.05     1.8%
coating            3.000         ±0.3    63.2%
----------------------------------------------------
chain nominal  38.000   worst-case 38.000 +0.650/-0.650  -> 37.350 .. 38.650
spec           37.5 .. 38.5
RSS (3σ)       ±0.377  -> 37.623 .. 38.377
worst-case     FAIL (low by 0.150, high by 0.150)
RSS            PASS
```

Exit code 0 = at least one model passes, 1 = both fail, 2 = bad input.

## Worked example

`examples/stack.csv` holds the four dimensions above (`10±0.1`, `20±0.2`, `5±0.05`, `3±0.3`):

- Sum of tolerances = 0.1 + 0.2 + 0.05 + 0.3 = **0.65** → worst-case envelope 37.35..38.65.
- RSS = √(0.1² + 0.2² + 0.05² + 0.3²) = √0.1425 = **0.377** → 37.623..38.377.
- Spec 38 ± 0.5 (37.5..38.5): worst-case misses by 0.15 on both ends, RSS passes.

Action: `coating` contributes 63.2% of the variance — tighten it from ±0.3 to ±0.1 and the
worst case becomes 38 ± 0.45 (37.55..38.45), which clears the spec with no statistical
argument needed.

## Failure cases

- **Systematic (biased) process**: if a dimension is not centered in its tolerance, RSS
  understates the real spread. Use `--sim` with an explicit bias, or keep to worst-case.
- **Non-independent dimensions**: two features from one tool wear together, so their errors
  correlate and RSS is optimistic. Use worst-case for correlated pairs.
- **GD&T position tolerance** is not an additive scalar; a chain that includes a positional
  callout needs a datum-based stack-up, not this script.
- **Asymmetric tolerances** use `plus`/`minus` columns; the worst-case envelope then adds
  plus on one side and minus on the other — check the printed values rather than assuming
  symmetry.
- Temperature, wear and spring-back are separate random variables; put them in the CSV as
  their own rows with justified tolerances rather than hiding them in a fudge factor.

## Verify

```bash
python3 scripts/tol_stack.py --self-test
```

Asserts worst-case ±0.65 and RSS ±0.37749 for the sample, that the spec check reports the
right pass/fail pair, that asymmetric columns are honored, and that `--sim` mean/std agree
with the analytic values within Monte-Carlo error.
