---
name: beam-deflection-check
description: Use when checking a steel or wood beam's maximum deflection against a span/360 (or custom) serviceability limit from span, load, E and I.
---

# Beam Deflection Check

Serviceability checks fail on sag, not stress. This computes the maximum deflection
for the four standard cases — simply supported or cantilever, uniform or point load —
using the closed-form formulas, then compares it with the span/360 limit.

## When to use

- Preliminary sizing of a floor joist, lintel, shelf beam or canopy.
- Checking whether a beam section passes a deflection limit before detailed analysis.
- Comparing two candidate sections (change `--i` and re-run).
- Sanity-checking a calculator or textbook answer.
- Documenting why a beam is oversized for its span.

Not for: combined loading, continuous/multi-span beams, non-prismatic sections,
dynamic/vibration checks, shear or bending stress (use a section check), or anything
where a building code requires a stamped calculation.

## Inputs

- `--support`: `simply-supported` or `cantilever`.
- `--load`: `uniform` (with `--w` in kN/m) or `point-center` / `point-tip`
  (with `--p` in kN). Only `point-center` is valid for simply supported;
  `point-tip` for cantilever.
- `--span`: span in metres (for a cantilever, the length from support to tip).
- `--e`: Young's modulus in GPa (steel ≈ 200, glulam ≈ 11, softwood ≈ 10).
- `--i`: second moment of area in cm⁴ (from a section table; 1 cm⁴ = 1e-8 m⁴).
- `--limit-ratio`: allowable span/ratio, default 360.

## Steps

1. **Collect the section properties** from the beam table: `E` in GPa and `I` in cm⁴
   (convert from mm⁴ by dividing by 10,000).
2. **Run the check**:

   ```bash
   python3 scripts/beam_deflection.py --support simply-supported --load uniform \
       --span 6 --w 10 --e 200 --i 8000
   ```

3. **Read the result**:
   - `Max deflection` in mm and as an `L/N` ratio (higher N is stiffer).
   - `Allowable` = span/limit in mm.
   - `PASS` / `FAIL`; exit status 0 or 1 matches.
4. **Check the formulas** used, from the printed line:
   - simply supported, uniform: `5 w L⁴ / (384 E I)`
   - simply supported, center point: `P L³ / (48 E I)`
   - cantilever, uniform: `w L⁴ / (8 E I)`
   - cantilever, tip point: `P L³ / (3 E I)`
5. **Adjust the section** (`--i`) or span until it passes, then confirm stress
   separately.

## Expected output

```
Formula: delta = 5/384 * load * L^4 / (E*I)
Max deflection: 10.55 mm  (L/569)
Allowable (L/360): 16.67 mm -> PASS
```

Exit status: 0 on PASS, 1 on FAIL, 2 on invalid inputs (missing `--w`/`--p`, unknown
support/load combination, non-positive span, E or I).

## Worked example

A 6 m simply supported steel beam (E = 200 GPa, I = 8000 cm⁴) carrying 10 kN/m:

```bash
$ python3 scripts/beam_deflection.py --support simply-supported --load uniform --span 6 --w 10 --e 200 --i 8000
Formula: delta = 5/384 * load * L^4 / (E*I)
Max deflection: 10.55 mm  (L/569)
Allowable (L/360): 16.67 mm -> PASS
```

10.55 mm < 16.67 mm, so the section passes but with only 63% of the allowance used;
halving `--i` to 4000 cm⁴ doubles the sag to 21.09 mm and fails. For the same load on
a 6 m cantilever the sag is 9.6× larger (101.25 mm) — support type matters more than
section choice here.

## Failure cases

- **Wrong support/load pair** (e.g. `--load point-center` with a cantilever) exits 2;
  use `point-tip` for cantilevers.
- **Units**: `--span` is metres and `--w` is kN/m, but `--i` is cm⁴. Passing mm⁴
  directly overstates stiffness by 10,000×.
- **Full-length uniform load only**: partial or trapezoidal loads are not modeled.
- **Self-weight omitted**: add the beam's own kN/m to `--w` for a realistic check.
- **Shear deformation ignored**: the Euler–Bernoulli formulas underestimate deflection
  for very deep beams (span/depth < ~10).
- **Creep/long-term deflection** for timber and concrete is not included; apply a
  creep factor to the result using the material code.
- **Stress not checked**: a section can pass on deflection and still fail in bending;
  verify section modulus separately.
- **Composite or non-prismatic members** need a structural analysis program.

## Verify

```bash
python3 scripts/beam_deflection.py --self-test
```

Asserts the closed-form coefficients (simply supported uniform 10.55 mm, cantilever
16× center-point, cantilever uniform 9.6× simply supported), inverse scaling with E·I,
PASS/FAIL rendering, exit behavior and invalid-input rejection.
