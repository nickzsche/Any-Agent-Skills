---
name: image-size-budget
description: Use when you need to estimate an image's encoded file size from its pixel dimensions, or the maximum resolution that fits a byte budget such as an email attachment, web hero or app-store limit.
---

# Image Size Budget

Encoded image size is roughly pixels × bits per pixel. This estimates the kilobytes for
a given width and height at a chosen codec quality, and the reverse: how many pixels
fit under a target size. It is an estimate for planning, not a substitute for encoding.

## When to use

- Choosing a resolution so a hero image stays under 200 KB.
- Checking whether a 4K screenshot can be emailed before you export it.
- Deciding between WebP and JPEG for a thumbnail grid with a total byte budget.
- Sizing a sprite sheet or icon set against an app package limit.

Not for: exact sizes (encode the file and `ls` it), vector formats, or per-image
compression that varies strongly with content (noise, gradients).

## Inputs

- `--width`, `--height` in pixels.
- Either `--format` (uses a typical bits-per-pixel for that codec/quality) or `--bpp` directly.
  Defaults: `--bpp 0.5` if neither is given.
- `--target-kb`: optional; prints the pixel budget that fits that size.

Typical bits per pixel for photographic content: PNG 4.0, lossless WebP 3.5, JPEG q90 1.5,
JPEG q75 0.8, WebP q80 0.6, AVIF q50 0.4. Flat UI graphics compress far better; noise
compresses worse.

## Steps

1. **Count the pixels**: width × height.
2. **Pick the codec** you will actually ship.
3. **Run**:

   ```bash
   python3 scripts/image_size_budget.py --width 1920 --height 1080 --format webp-q80 --target-kb 300
   ```

4. **Compare** the estimate with the target; if over, halve the width and height
   (quarter the pixels) or drop a quality tier.
5. **Verify** with a real encode; the estimate is within roughly ±30% for photos.

## Expected output

```
1920x1080 = 2,073,600 pixels
Assumed webp-q80 at 0.6 bits/pixel
Estimated size: 152 KB (0.15 MB)
To fit 300 KB at 0.6 bpp: at most 4,096,000 pixels (~2023x2023 square)
```

Exit status: 0 on success, 2 on invalid inputs (non-positive dimensions, bpp or target).

## Worked example

A 1920×1080 hero image exported as WebP at quality 80, with a 300 KB budget:

```bash
$ python3 scripts/image_size_budget.py --width 1920 --height 1080 --format webp-q80 --target-kb 300
1920x1080 = 2,073,600 pixels
Assumed webp-q80 at 0.6 bits/pixel
Estimated size: 152 KB (0.15 MB)
To fit 300 KB at 0.6 bpp: at most 4,096,000 pixels (~2023x2023 square)
```

About 152 KB, half the budget. Switching to PNG (`--format png`) gives about 1,012 KB,
over the limit — so WebP stays. For a 300 KB cap you could go up to ~4 megapixels.

## Failure cases

- **PNG on a photo**: 4 bpp makes a 2 MP image a megabyte; use a lossy codec.
- **Content that defeats the estimate**: a noisy texture at q80 may be 2× the estimate;
  a flat illustration 0.3×. Always encode to confirm.
- **Alpha channel**: PNG and WebP with transparency add bits; raise `--bpp`.
- **Target with bpp 0**: rejected with exit 2.
- **Email limits**: Gmail's 25 MB is the encoded message, not the attachment; base64 adds
  a third. Budget 18 MB of attachments.

## Verify

```bash
python3 scripts/image_size_budget.py --self-test
```

Asserts 1920×1080 at 0.5 bpp is 126.5625 KB, a 300 KB target allows 4,915,200 pixels at
0.5 bpp and 2,457,600 at 1.0 bpp, and that zero width raises.
