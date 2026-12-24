---
name: screw-thread-engagement
description: Use when deciding how deep a machine screw must thread into a tapped hole to hold reliably.
---

# Screw Thread Engagement

Checks a tapped-hole design against the length-to-diameter rule of thumb for the
internal thread material and counts engaged threads. It does not calculate
strip strength, preload or torque — use the machinery handbook for those.

## When to use

- Sizing a blind hole depth or boss height for a machine screw.
- Reviewing why a screw pulled its threads out of a soft part.

Not for: wood screws, self-tapping screws, thread inserts (helicoil), or
fatigue-loaded aerospace joints.

## Inputs

- `--diameter-mm` major diameter (e.g. 6 for M6).
- `--pitch-mm` thread pitch (e.g. 1.0 for M6 coarse).
- `--engaged-mm` length of full thread engagement (screw tip to head, minus any
  unthreaded shank and the hole's runout/chamfer).
- `--material` internal thread material: steel, stainless, titanium, brass,
  aluminum, plastic (default steel).
- Optional `--json`.

## Steps

1. Measure the engaged length honestly: exclude the screw's plain shank, the
   hole chamfer and the last ~1–2 incomplete threads at the drill point.
2. Run `python3 scripts/thread_engagement.py`.
3. If the ratio is under the material minimum, add depth (blind hole) or a
   thread insert / through-bolt + nut (soft materials).
4. Re-run until `OK`.

Rule of thumb used: 1 × D for steel/stainless/titanium, 1.5 × D brass,
2 × D aluminum, 2.5 × D plastic, and at least 6 full threads.

## Expected output

Engaged thread count, engagement as a multiple of diameter, the material
minimum, and warnings when either rule fails.

## Worked example

```bash
$ python3 scripts/thread_engagement.py --diameter-mm 6 --pitch-mm 1 --engaged-mm 6 --material aluminum
M6 x 1 screw, 6 mm engaged in aluminum
engaged threads   6.0
engagement       1.00 x D  (min 2 x D for aluminum)
engagement 1.00xD < 2xD for aluminum
```

6 mm of M6 engagement is fine in steel but only half of the 2 × D rule for
aluminum; deepen the hole to 12 mm or use a steel insert.

## Failure cases

- **Engaged length counts the unthreaded shank** — the check passes but the
  real joint has 2 threads. Measure only full-profile thread.
- **Plastic creep**: the ratio rule is static; plastic threads relax under
  preload and need inserts regardless of depth.

## Verify

`python3 scripts/thread_engagement.py --self-test` prints `self-test ok`.
