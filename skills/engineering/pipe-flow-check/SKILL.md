---
name: pipe-flow-check
description: Use when sizing or checking a liquid pipe run: velocity, Reynolds number, Darcy friction factor and head loss from diameter, flow and length.
---

# Pipe Flow Check

Given internal diameter and flow rate, this computes velocity, Reynolds number,
flow regime, Darcy friction factor (Swamee-Jain approximation) and head loss by
Darcy-Weisbach, then flags velocities outside the usual 0.3–2.5 m/s band and optional
head-loss caps.

## When to use

- Quick sizing of a water, HVAC or process pipe from a flow rate.
- Checking whether an existing line is too fast (erosion/noise) or too slow (sediment).
- Estimating pump head for a straight run before adding fittings.
- Sanity-checking a hydraulic calculation or a vendor's numbers.
- Comparing two diameters for the same duty.

Not for: fittings and minor losses (add K-values separately), compressible/gas flow,
two-phase flow, pipe wall thickness/pressure rating, or pump curves. Friction factor
above Re ≈ 4000 is the Swamee-Jain approximation of Colebrook-White (within ~1%).

## Inputs

- `--diameter`: internal diameter in mm (not nominal DN — use the actual ID).
- `--flow`: volumetric flow in m³/h.
- `--length`: straight pipe length in m.
- `--roughness`: absolute roughness in mm (default 0.045 for commercial steel;
  ~0.0015 for PVC, ~0.15 for cast iron).
- `--viscosity`: kinematic viscosity in cSt (mm²/s; default 1.0 for water at 20 °C;
  ~1.004 at 20 °C, 0.55 at 50 °C).
- `--max-velocity`: allowed velocity in m/s (default 2.5).
- `--max-head-loss`: optional head-loss ceiling in m.

## Steps

1. **Get the real internal diameter** from the pipe datasheet (schedule-dependent for
   steel).
2. **Run the check**:

   ```bash
   python3 scripts/pipe_flow_check.py --diameter 50 --flow 10 --length 30
   ```

3. **Read the four lines**:
   - Velocity — compare with typical limits (pressure lines 1.5–3 m/s, suction
     0.6–1.5 m/s, gravity drains self-cleansing ≥ 0.6 m/s).
   - Reynolds and regime — laminar `< 2000`, transitional 2000–4000, turbulent `> 4000`.
     Laminar uses `f = 64/Re`; turbulent uses Swamee-Jain.
   - Friction factor and head loss — `h_f = f (L/D) v²/(2g)`.
4. **PASS/FAIL** — exit 0 if within velocity and head-loss limits, 1 otherwise.
   Lower the flow, raise the diameter, or reduce length to fix a FAIL.
5. **Add minor losses** by converting fittings to equivalent length (or K-values) and
   adding to `--length`; add static lift separately when sizing a pump.

## Expected output

```
Velocity: 1.41 m/s  (D=50 mm, Q=10 m3/h)
Reynolds: 70,736 (turbulent)
Friction factor f: 0.0228
Head loss: 1.40 m over 30 m  -> PASS
```

Exit status: 0 when velocity is within limits and head loss (if capped) is under the
cap, 1 when any check fails, 2 on non-positive diameter/flow/length or bad roughness/
viscosity.

## Worked example

10 m³/h through 50 mm ID steel pipe over 30 m:

```bash
$ python3 scripts/pipe_flow_check.py --diameter 50 --flow 10 --length 30
Velocity: 1.41 m/s  (D=50 mm, Q=10 m3/h)
Reynolds: 70,736 (turbulent)
Friction factor f: 0.0228
Head loss: 1.40 m over 30 m  -> PASS
```

Area is 0.001963 m², velocity 1.4147 m/s, Re = vD/ν ≈ 70,736. Increasing flow to
60 m³/h gives ~8.5 m/s, which fails the velocity check (`> 2.5 m/s`), while a 200 mm
pipe at 5 m³/h drops below 0.3 m/s and fails the low-velocity check. Passing
`--max-head-loss 0.1` fails this same run with `head loss 1.40 m > 0.1 m`.

## Failure cases

- **Nominal vs internal diameter**: using DN50 for a thick-walled pipe overstates the
  bore and understates velocity; always use ID in mm.
- **Unit slips**: flow is m³/h here (divide by 3600 for m³/s), not L/s; 1 L/s = 3.6 m³/h.
- **Kinematic viscosity**: water at 20 °C ≈ 1.0 cSt; hot water (~0.3 at 90 °C) or oil
  (~100+ cSt) changes Re and the regime completely — pass `--viscosity`.
- **Fittings ignored**: elbows, valves and tees can add more head than the straight
  pipe; add equivalent lengths to `--length` or compute minor losses separately.
- **Transitional regime (2000–4000)**: the script treats anything ≥ 2000 as turbulent
  with Swamee-Jain; friction in the transition band is uncertain — avoid designing there.
- **Roughness** is an assumption; aged steel can be 0.1–0.5 mm, and the default 0.045
  underestimates head loss in old pipes.
- **Compressible or two-phase flow** is out of scope; this is incompressible liquid.
- **Velocity thresholds** are defaults, not code requirements; adjust
  `--max-velocity` and check low-velocity flags manually for your service.

## Verify

```bash
python3 scripts/pipe_flow_check.py --self-test
```

Asserts velocity and Reynolds for the 50 mm / 10 m³/h example, Swamee-Jain friction
factor against an independent computation, Darcy-Weisbach head loss, laminar `64/Re`,
high-velocity and low-velocity failures, head-loss cap failure, PASS/FAIL rendering,
and invalid-input rejection.
