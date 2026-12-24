---
name: frame-budget-breakdown
description: Use when per-system millisecond costs must be checked against a target frame rate to find what is eating the frame budget.
---

# Frame Budget Breakdown

Splits a frame time budget (1000 / fps ms) across named systems and reports how
much each consumes and what is left. It does not profile anything — you supply
the measured per-system costs from your profiler.

## When to use

- You have profiler numbers (render 4.2 ms, physics 1.5 ms) and want to know if
  they fit in 16.67 ms.
- Deciding which system to optimise first: the largest percentage is the target.
- Comparing a 60 fps and a 120 fps target for the same workload.

Not for: GPU vs CPU frame time, vsync or input latency — those need a profiler.

## Inputs

- `--fps` target frame rate, default 60.
- One or more `name=ms` entries, e.g. `render=4.2 physics=1.5`.
- Optional `--json`.

## Steps

1. Take per-system costs from your profiler's CPU frame section.
2. Run the script with each `name=ms` pair.
3. Read the `remaining` line; if it prints `OVER BUDGET`, the slowest system
   (listed first) is where to start.
4. Re-run after each optimisation to confirm the saving is real.

## Expected output

Header line with frame ms, used ms and remaining ms, then one row per system
sorted largest-first with percentage of the frame, then `OK` or `OVER BUDGET`.

## Worked example

```bash
$ python3 scripts/frame_budget.py --fps 60 render=4.2 physics=1.5 ai=0.8
frame 16.667 ms @ 60 fps | used 6.5 | remaining 10.167 ms
  render         4.20 ms   25.2%
  physics        1.50 ms    9.0%
  ai             0.80 ms    4.8%
OK
```

Render uses a quarter of the frame; the remaining 10 ms is headroom. At
`--fps 120` the same workload still fits (8.33 ms budget) but with 1.8 ms spare.

## Failure cases

- **`--fps 0`** raises `ValueError`; the frame budget would be infinite.
- **Malformed entry** such as `render` without `=ms` raises `ValueError`.
- **Costs that only include CPU time** look on-budget while the GPU is the real
  bottleneck; pair with a GPU timer.
- **Frame spikes** (GC, loading) are invisible in averages — use the 99th
  percentile costs, not the mean.

## Verify

```bash
python3 scripts/frame_budget.py --self-test
```

Checks the 60 fps budget is 16.667 ms, the used total, the remaining headroom,
that the workload fails a 120 fps budget at 10 ms render, and rejection of
zero fps.
