---
name: theme-contrast-matrix
description: Use when you have a set of foreground and background colours and need every pair's WCAG contrast ratio and AA or AAA pass/fail at a glance.
---

# Theme Contrast Matrix

Scores any list of foreground/background colour pairs with the WCAG 2.x
contrast ratio and grades each pair: AAA, AA, AA large text only, or FAIL. It
evaluates pairs you give it; it does not generate a palette or test every
combination automatically.

## When to use

- Checking a dark theme's text, muted-text and link colours against the
  background before shipping.
- Verifying that a brand colour works for body text or only for headings.
- Auditing a design token file where each token pairs with a known surface.

Not for: contrast against gradient or image backgrounds (pick the worst-case
To audit tokens defined in a CSS file (`--text: --bg`), use `color-contrast-tokens`;
this skill takes literal colours on the command line.
region), colour-blindness simulation, or choosing harmonious colours.

## Inputs

Arguments come in pairs: `fg bg [fg bg ...]`, each a 3- or 6-digit hex colour
with or without `#`. `--json` for a list of result objects.

## Steps

1. List the text colours and the surface each one sits on.
2. Run `python3 scripts/contrast.py "#0b0b0b" "#ffffff" "#767676" "#ffffff"`.
3. Any FAIL line must change: darken the foreground or lighten the surface
   until the ratio reaches 4.5 for body text (3 for ≥ 18 pt or 14 pt bold).
4. Re-run after the change; keep the passing list as the theme's reference.

## Expected output

A table of foreground, background, ratio (`n.nn:1`) and grade.

## Worked example

```bash
$ python3 scripts/contrast.py "#0b0b0b" "#ffffff" "#767676" "#ffffff" "#999999" "#ffffff"
FG        BG          Ratio  Grade
#0b0b0b   #ffffff    19.68:1  AAA
#767676   #ffffff     4.54:1  AA
#999999   #ffffff     2.85:1  FAIL
```

#767676 is the classic light-grey minimum for AA body text on white; #999999
fails and may be used only for disabled or decorative text.

## Failure cases

- **Odd number of colours** is a usage error; every foreground needs a
  background.
- **Invalid colour** (`#12g45z`, `red`) exits 2; convert named colours to hex.
- **Transparent surfaces**: the ratio is computed against the given hex, not
   what shows through — flatten transparency onto its real background first.
- **AA large only** grades still fail for body text; reserve those pairs for
   headings.
- **Ratio is not legibility**: font, weight and size still matter at 4.5:1.

## Verify

```bash
python3 scripts/contrast.py --self-test
```

The self-test checks black-on-white = 21:1, #777 on white = 4.48 (fails AA),
#767676 on white passes AA but not AAA, and the FAIL / AAA grades.
