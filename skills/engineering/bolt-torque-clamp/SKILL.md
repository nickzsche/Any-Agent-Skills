---
name: bolt-torque-clamp
description: Use when you need the tightening torque and clamp load for a metric steel bolt of a given size and grade.
---

# Bolt Torque Clamp

Computes preload and tightening torque for ISO metric coarse-thread bolts
(M6–M36, grades 8.8 / 10.9 / 12.9) using the nut-factor model
`T = K · F · d`, with the tensile stress area from ISO 898. It can also invert
the model: given a torque wrench setting, it reports the clamp load produced.
It does not cover shear, fatigue, joint slip or non-steel fasteners.

## When to use

- Choosing a torque wrench setting for a bolted joint without a vendor table.
- Checking whether a torque called out on a drawing over-preloads the bolt
  (fraction above ~0.9 of proof load risks yielding).
- Sizing a bolt for a required clamp load.

## Inputs

- `--diameter-mm`: nominal diameter (6, 8, 10, 12, 16, 20, 24, 30 or 36).
- `--grade`: `8.8`, `10.9` or `12.9`.
- `--preload-fraction`: target preload as a fraction of proof load (default 0.7).
- `--k`: nut factor (default 0.2; ~0.15 lubricated, up to 0.3 for rough or
  plated surfaces).
- `--torque-nm` to invert the model instead of using a fraction.
- Optional `--json`.

## Steps

1. Identify the bolt marking on the head (e.g. `8.8`) and its nominal diameter.
2. Pick the preload fraction: 0.7 is the usual recommendation for static
   joints; use 0.6 or less for joints that see bending or are assembled without
   a calibrated wrench.
3. Set `--k` to match the lubrication state of the threads.
4. Run `python3 scripts/bolt_torque.py --diameter-mm D --grade G`.
5. Compare the printed `Torque scatter` range with your wrench accuracy; if
   the low end does not give enough clamp and the high end approaches the
   proof load, lubricate the threads to narrow `k`.
6. If checking an existing callout, add `--torque-nm` and read the resulting
   preload fraction instead.

## Expected output

Tensile stress area, proof load, preload in kN, torque in N·m and the torque
range caused by typical nut-factor scatter (k 0.15–0.25).

## Worked example

```bash
$ python3 scripts/bolt_torque.py --diameter-mm 10 --grade 8.8
Bolt:            M10 grade 8.8
Tensile area:    58.0 mm^2
Proof load:      34.8 kN
Preload:         24.4 kN (70% of proof, k=0.2)
Torque:          48.7 N*m
Torque scatter:  36.5 - 60.9 N*m for k in [0.15, 0.25]
```

An M10 8.8 bolt tightened to 48.7 N·m carries about 24 kN of clamp. The
scatter range shows why unlubricated torque control is imprecise: the same
wrench reading may produce anything from 18 to 30 kN.

## Failure cases

- **Torque above the proof-load level**: a 12.9 bolt is not "stronger" in
  clamp when the joint needs 0.7 proof — the higher grade only allows a smaller
  bolt. If the computed torque exceeds the manufacturer's table, re-check `k`.
- **Short clamp length**: bolts gripping less than 2–3 diameters, or with soft
  gaskets, lose most of the preload after relaxation; this model assumes a
  rigid joint.

## Verify

`python3 scripts/bolt_torque.py --self-test` prints `bolt_torque: self-test passed`.
