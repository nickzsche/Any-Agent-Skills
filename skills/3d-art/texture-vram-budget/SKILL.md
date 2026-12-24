---
name: texture-vram-budget
description: Use when a texture set may exceed a VRAM budget and you need a smaller format.
---

# Texture VRAM Budget

Estimates the VRAM a square texture (or a set of them) consumes with a full
mip chain, across uncompressed and block-compressed formats, and suggests a
format that fits when the total busts a budget. It does not inspect real
image files or driver behaviour — it is the arithmetic for a texture budget
spreadsheet.

## When to use

- Deciding between 4K and 2K albedo maps for a game asset.
- Checking whether a texture array fits in a 4 GB card.
- Choosing BC1 over RGBA8 when memory is tight.

Not for: cubemaps (multiply by 6), render targets with MSAA, or streaming
budgets where only a subset is resident.

## Inputs

- `--size` width in pixels; the texture is assumed square and power-of-two.
- `--format` `rgba8`, `rgb565`, `rgba16f`, `bc1`, `bc3` or `bc7`.
- `--count` number of textures (array layers or files).
- `--budget-mb` warn and exit 1 when the total exceeds this.
- Optional `--json`.

## Steps

1. List the textures in the set with their resolution and format.
2. Run the script per group, or use `--count` for identical textures.
3. If `OVER BUDGET`, apply the `fits instead` format or halve the resolution.
4. Sum the groups manually against the card's usable VRAM (leave 20 % for
   geometry and render targets).

## Expected output

Base mip size, size with the mip chain, total for the count, and when over
budget the format that would fit.

## Worked example

```bash
$ python3 scripts/texture_memory.py --size 4096 --count 4 --budget-mb 256
Texture 4096x4096 rgba8 x4
base mip         64.0 MiB
with mip chain   85.33 MiB each
total            341.33 MiB

OVER BUDGET (256 MiB)
fits instead     bc1
```

Four 4K RGBA8 textures with mips are 341 MiB; BC1 cuts that to about 43 MiB
and fits the budget.

## Failure cases

- **Non power-of-two size** raises `ValueError`; the mip math assumes halving.
- **BC formats need 4×4 blocks**: a 2×2 texture still takes one block, so
  tiny textures waste space relative to the estimate.
- **BC3/BC7** are 8 bpp; BC1 is 4 bpp but only for opaque textures — alpha
  needs BC3 or BC7.
- **Driver overhead**: alignment and padding add a few percent; do not budget
  to the exact byte.

## Verify

```bash
python3 scripts/texture_memory.py --self-test
```

Checks 2048² RGBA8 → 16 MiB base / 21.33 MiB with mips, 6× BC1 → 16 MiB
total, 512² RGBA16F → 2 MiB base, and rejection of a non-power-of-two size.
