---
name: line-height-rhythm
description: Use when setting line-heights so every text size in a UI sits on the same baseline grid.
---

# Line-height Rhythm

Snaps line-height to a whole multiple of a baseline grid (8 px default) starting
from a 1.5 target. It does not set margins or font sizes — use the type scale
skill for those.

## When to use

- A design system's body/caption/heading text should align to a shared
  vertical rhythm.
- Reviewing a stylesheet whose line-heights are all slightly different.

## Inputs

- `--font` size in px (repeat for each step in your type scale).
- `--baseline` grid unit in px (default 8).
- Optional `--json`.

## Steps

1. List the font sizes in your type scale.
2. Run `python3 scripts/line_height.py --font ...` for each.
3. Copy the snapped `line-height` values into the stylesheet; keep margins and
   paddings as multiples of the same baseline so blocks line up.
4. If a size lands on an awkward ratio (<1.2 or >1.7), nudge the font size by
   1 px rather than breaking the grid.

## Expected output

Per font size: snapped line-height in px, the resulting unitless ratio and the
number of grid units. Ratios outside 1.2–1.7 are flagged.

## Worked example

```bash
$ python3 scripts/line_height.py --font 16 --font 20 --font 32
  font  line-height  unitless   grid
    16           24      1.50     3u
    20           32      1.60     4u
    32           48      1.50     6u
```

16 px body lands on 24 px (exactly 1.5). 20 px overshoots to 32 px (1.6)
because 24 px would be only 1.2 — drop it to 19 px or accept the looser
leading.

## Failure cases

- **Small baseline (4 px) with large text**: the snap distance is tiny and the
  ratio table looks fine, but nothing actually lines up between blocks — use
  margins that are also multiples of the baseline.

## Verify

`python3 scripts/line_height.py --self-test` prints `self-test ok`.
