---
name: gear-ratio-speed
description: Use when a gear train's ratio, output speed, or torque multiplier needs calculating.
---

# Gear Ratio Speed

Multiplies tooth-count ratios across one or more gear stages to give the overall
ratio, output RPM from an input RPM, and the torque multiplier. It is a kinematic
calculation; it ignores efficiency, backlash, tooth geometry, manufacturing
tolerances, and motor torque curves.

## When to use

- Sizing a motor-and-gearbox for a robot, winch, or conveyor.
- Checking a compound gear train's output speed before buying parts.
- Converting a target output RPM into a required input RPM.
- Confirming a catalog gearbox's stated ratio matches its tooth counts.

Not for: planetary gearboxes with carrier geometry, belt/chain sprocket
alignment, or structural tooth-load (Lewis/AGMA) checks.

## Inputs

- `--pairs` comma-separated `driver:driven` tooth counts, one per stage in
  power-flow order (e.g. `20:40,15:45`).
- `--rpm` input speed at the first driver (default 1000).
- `--torque` optional input torque, to also print output torque.
- Optional `--json`.

## Steps

1. List each stage's driver (input gear) and driven (output gear) tooth counts
   in order from the motor outward.
2. Run with `--rpm` set to your motor's rated speed under load, not its no-load
   speed.
3. Read `overall ratio`; a value above 1 is a reduction (slower, more torque),
   below 1 is overdrive.
4. `output rpm` = input rpm ÷ overall ratio. Check it against the requirement.
5. Torque multiplier equals the reduction ratio in the ideal case; real trains
   lose a few percent per spur stage. Add `--torque` to see the ideal output.

## Expected output

Stage lines with each ratio, then overall ratio, input RPM, output RPM, torque
multiplier, and (when `--torque` is given) output torque. `--json` returns the
same fields including a `stages` array.

## Worked example

```bash
$ python3 scripts/gear_ratio.py --pairs 20:40,15:45 --rpm 1500 --torque 2.0
Gear train
stage 1  20:40  ratio 2
stage 2  15:45  ratio 3
overall ratio       6 : 1 (reduction)
input rpm           1500
output rpm          250
torque multiplier   6
output torque       12 (from 2)
```

Two stages of 2:1 and 3:1 give 6:1 total: 1500 RPM becomes 250 RPM and 2 N·m
becomes an ideal 12 N·m (before efficiency losses).

## Failure cases

- **Zero or negative teeth** raise `ValueError`; the CLI prints a traceback
  unless you validate the argument first.
- **Idler gears** that mesh between driver and driven do not change the ratio,
  but they must be listed as two stages (`a:idler,idler:b`) or omitted — listing
  them as one stage is wrong.
- **Efficiency ignored**: a 3-stage spur train is typically 90-95% efficient per
  stage, so real output torque is 5-15% lower. Apply your own derating.
- **Planetary stages** carry a ratio of `(sun + ring) / sun` when the carrier is
  driven, which is not a simple tooth pair; compute that stage separately.
- **Units**: RPM in, RPM out; torque is in whatever unit you pass (the multiplier
  is dimensionless).

## Verify

```bash
python3 scripts/gear_ratio.py --self-test
```

The self-test checks 20:40 → 2:1 at 1000 RPM → 500 RPM, the two-stage 6:1
ratio at 1500 → 250 RPM, an overdrive pair 40:20 at 1000 → 2000 RPM with
0.75 output torque from 1.5, and rejection of zero teeth.
