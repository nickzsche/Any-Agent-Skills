---
name: spring-rate-calculator
description: Use when designing or checking a helical compression spring and you need its stiffness from wire diameter, coil diameter and active coil count.
---

# Spring Rate Calculator

Computes the spring rate k = G·d⁴ / (8·D³·n) for a helical compression spring
in N/mm and lbf/in, plus the spring index C = D/d with a manufacturing
warning when C is outside the usual 5–12 range. It covers the geometry–rate
relationship only; it does not check stress, solid height, buckling or fatigue
life.

## When to use

- Picking wire and coil dimensions to hit a target stiffness.
- Working out how many active coils a replacement spring needs.
- Sanity-checking a supplier's quoted rate.

Not for: extension or torsion springs (different formulas), or a spring
that must be validated for stress — use the manufacturer's software for that.

## Inputs

- `--wire-d`: wire diameter d in mm.
- `--mean-d`: mean coil diameter D in mm (outside diameter minus one wire
  diameter).
- `--active-coils`: number of active coils n. Closed-and-ground ends: total
  coils minus 1.5 to 2; plain ends: total minus 0.5.
- `--material`: steel (default, G = 79.3 GPa), stainless (69.0),
  phosphor-bronze (44.7), titanium (41.4).
- `--json` for machine output.

## Steps

1. Measure d and D; count active coils (or subtract end coils from the total).
2. Run `python3 scripts/spring_rate.py --wire-d 2 --mean-d 20 --active-coils 8`.
3. Check the spring index warning: C < 5 is hard to wind, C > 12 is unstable.
4. Rate scales with d⁴, so a 10 % thicker wire gives about 46 % more rate;
   D³ and n are in the denominator — doubling coils halves the rate.
5. Compare with the target; adjust n first (cheapest change), then d and D.

## Expected output

Spring index, rate in N/mm and lbf/in, and an index warning when applicable.
`--json` returns `{index_C, rate_N_per_mm, rate_lbf_per_in, index_warning}`.

## Worked example

```bash
$ python3 scripts/spring_rate.py --wire-d 2 --mean-d 20 --active-coils 8
Spring index C = D/d      : 10.0
Spring rate k             : 2.4781 N/mm
                          : 14.1505 lbf/in
```

79300·2⁴ / (8·20³·8) = 2.478 N/mm. Halving the coils to 4 would double the
rate to about 4.96 N/mm.

## Failure cases

- **C = 4** (`--mean-d 8` with the same wire) prints the warning: feasible on
  special machines but costly and stressed.
- **Unknown material** exits 2 listing the options; add its shear modulus to
  the `G` table if it is a material you use often.
- **Active coils miscounted** (using total coils) understates the rate by
  20–30 %; subtract the end coils.
- **Non-circular wire or non-Helical shapes**: the formula assumes round wire
  and a helix; die springs and rectangular wire need the manufacturer's data.
- **Negative or zero inputs** exit 2.

## Verify

```bash
python3 scripts/spring_rate.py --self-test
```

The self-test checks the worked-example rate, the index warning at C = 4,
and that the stainless rate scales with its shear modulus.
