---
name: print-time-estimate
description: Use when you want a rough 3D print duration from model height, layer height and per-layer path lengths before slicing, to decide whether a print fits the time you have.
---

# Print Time Estimate

Estimates a print's duration from layer count, per-layer perimeter and infill lengths, travel
time and retraction count. A quick sanity check before a full slice, useful for choosing a
layer height or deciding whether a job fits overnight.

## When to use

- Quoting a print time before slicing.
- Deciding between 0.2 mm and 0.28 mm layer heights for a deadline.
- Checking whether a tall model fits the printer's overnight window.

Not for: exact times (slice it), support-heavy models (supports add path length the model does
not know), or resin printers.

## Inputs

- `--height`: model height in mm.
- `--layer`: layer height in mm, default 0.2.
- `--perimeter-mm`: perimeter path length per layer in mm (from a slicer's per-layer statistics).
- `--infill-mm`: infill path length per layer in mm.
- `--speed`: perimeter print speed in mm/s, default 60.
- `--infill-speed`: infill speed in mm/s, default 80.
- `--travel`: non-print travel time per layer in seconds, default 4.
- `--retractions`: total retraction count, default 0.

## Steps

1. **Get** per-layer path lengths from a previous slice of a similar model, or estimate from
   the cross-section.
2. **Run**:

   ```bash
   python3 scripts/print_time_estimate.py --height 120 --layer 0.2 --perimeter-mm 480 --infill-mm 1500
   ```

3. **Compare** with the time window; a note appears above 12 hours.

## Expected output

```
Layers: 600
Estimated print time: 5.21 h (312 min)
```

Exit status: 0 on success, 2 on bad input.

## Worked example

```bash
$ python3 scripts/print_time_estimate.py --height 120 --layer 0.2 --perimeter-mm 480 --infill-mm 1500
Layers: 600
Estimated print time: 5.21 h (312 min)
$ echo $?
0
```

Switching to `--layer 0.28` gives 429 layers and about 3.75 h: the same model prints in 72% of
the time with a slightly rougher surface.

## Failure cases

- **Floating-point layers**: 120 / 0.2 is 599.9999 in binary; the script rounds with an epsilon
  so the result is 600, not 601.
- **Supports**: a model needing supports can double the path length; add the support length to
  `--perimeter-mm` or slice instead.
- **First layer**: the first layer prints slower; the model ignores this and adds a flat 5
  minutes for heat-up and cool-down.
- **Zero speed**: `--speed 0` → exit 2.

## Verify

```bash
python3 scripts/print_time_estimate.py --self-test
```

Asserts the layer count, the per-layer arithmetic, that thicker layers print faster, and the
floating-point layer edge case.
