---
name: pcb-trace-current
description: Use when sizing a PCB trace or plane for a current and checking how wide the copper must be for a given temperature rise.
---

# PCB Trace Current

Applies the IPC-2221 formula `I = k · ΔT^0.44 · A^0.725` for external and
internal layers, in either direction: current from width, or width from
current. It is an estimate for steady-state heating of a single trace; it does
not replace thermal simulation for dense boards, copper pours or continuous
max load, and it does not model fusing (trace as a fuse).

## When to use

- "How wide must a 5 V rail be to carry 4 A with 20 °C rise?"
- Reviewing a hobby board where a motor supply runs through a 0.3 mm trace.
- Deciding between 1 oz and 2 oz copper for a power layer.

## Inputs

- `--thickness`: copper weight in oz/ft² (1 oz ≈ 35 µm).
- Either `--width` (mm) to get the current, or `--current` (A) to get the width.
- `--temp-rise`: allowed rise in °C (default 10).
- `--layer external|internal` (default external; internal layers carry about
  half the current for the same size).

## Steps

1. Find the copper weight in the fab's stackup (default 1 oz on most cheap
   2-layer boards).
2. Decide the acceptable temperature rise above ambient — 10 °C is
   conservative; 20–30 °C is common for hobby boards.
3. Run `python3 scripts/trace_current.py --current 4 --thickness 1 --temp-rise 20`.
4. Round the width up to the next value your design rules allow (e.g. 0.4 mm),
   and for internal layers re-run with `--layer internal` — expect roughly
   double the width.
5. For currents above ~10 A prefer a copper pour or a busbar over a trace.

## Expected output

Layer, width in mm, copper weight, temperature rise and the resulting current
(or the width solved for a current).

## Worked example

```bash
$ python3 scripts/trace_current.py --current 3 --thickness 1 --temp-rise 20
layer        external
width        0.898 mm
thickness    1.0 oz
temp_rise    20.0 °C
current      3.0 A

$ python3 scripts/trace_current.py --width 0.5 --thickness 1 --layer internal
layer        internal
width        0.5 mm
thickness    1.0 oz
temp_rise    10 °C
current      0.72 A
```

A 0.5 mm trace on the outside carries about 1.45 A at 10 °C rise; the same
trace buried between layers only about half that.

## Failure cases

- **Trace melts / discolours below the computed current**: check for a necked
  segment (vias, thermal relief spokes) — the narrowest part sets the limit.
- **Copper pour carrying the current**: the formula is for a trace of uniform
  width; a wide pour runs cooler than this estimate.

## Verify

`python3 scripts/trace_current.py --self-test` prints `trace_current: self-test passed`.
