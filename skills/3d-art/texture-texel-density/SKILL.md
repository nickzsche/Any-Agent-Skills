---
name: texture-texel-density
description: Use when checking 3D asset texel density (px/cm) or choosing a texture resolution.
---

# Texture Texel Density

Estimates texel density from a texture's pixel size and the largest real-world
dimension of the surface it covers, rates it against common thresholds, and
suggests the power-of-two resolution needed to hit a target density. It is a
single-surface calculation, not a UV-pack analyser.

## When to use

- Deciding whether a 2048 px texture is enough for a 2 m prop.
- Comparing assets across a scene for consistent texel density.
- Sanity-checking a texture budget before baking or exporting.
- Answering "what resolution do I need for 10 px/cm on a 60 cm hero asset?".

Not for: multi-material meshes with different densities, UV island packing
efficiency, lightmap resolution, or inspecting an actual GLB (use
gltf-primitive-budget for scene budgets).

## Inputs

- `--pixels` texture width/height in pixels (square textures).
- `--width-cm` the longest real-world dimension covered by this texture.
- `--height-cm` optional, if the surface is rectangular (the larger dimension
  drives density).
- `--target` target density in px/cm for the recommendation (default 10).

## Steps

1. Measure the object's largest face dimension in cm.
2. Run `python3 scripts/texel_density.py --pixels 2048 --width-cm 100`.
3. Read `density` and `rating`; below 5 px/cm will look soft even at mid
   distance, 25–50 is for hero close-ups.
4. For a different target, pass `--target`; the last line gives the
   next-power-of-two resolution (`1024`, `2048`, `4096`).
5. Keep density within ~2× across an asset set unless a specific piece is a
   hero close-up.

## Expected output

Five lines: largest face, texture size, density in px/cm and px/m, rating, and
the recommended resolution for the target density.

## Worked example

```bash
$ python3 scripts/texel_density.py --pixels 2048 --width-cm 100
largest face     100 cm
texture          2048 px
density          20.48 px/cm  (2048 px/m)
rating           typical (props, environment)
for target 10 px/cm  use 1024 px
```

The same 2048 px texture on a 60 cm prop gives 34.1 px/cm (high, hero range).
Halving to 1024 px on the 100 cm surface yields 10.24 px/cm — a "low" rating
but enough for background props.

## Failure cases

- **Non-square textures / UV islands**: the script divides pixels by the
  largest dimension; if the UV islands do not fill the texture, actual density
  is lower by the fill ratio. Multiply `density` by √fill for a rough correction.
- **Multi-material assets**: each material's texture maps a different area;
  run per material, not per object.
- **Units in meters**: pass cm (multiply meters by 100). Passing 2 for 2 m
  gives a 100× wrong density and a silly recommendation.
- **Non-power-of-two source**: the recommendation is rounded up to the next
  power of two regardless of the input texture size.
- **Target below what the texture supports** (`--target 5` on 2048/100) still
  recommends a smaller size; that is correct for budget, not a bug.
- **Zero or negative pixels/width** raises ValueError and exits non-zero in
  the library call.

## Verify

```bash
python3 scripts/texel_density.py --self-test
```

Asserts 20.48 px/cm and the "typical" rating for 2048 px on 100 cm, 5.12 px/cm
"low" for 1024 px on 200 cm, "overkill" for 4096 px on 50 cm, next-power-of-two
rounding, and rejection of 0 pixels.
