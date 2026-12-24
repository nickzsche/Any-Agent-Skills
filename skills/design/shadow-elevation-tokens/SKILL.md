---
name: shadow-elevation-tokens
description: Use when a UI needs a consistent set of box-shadow elevation levels as CSS custom properties instead of ad-hoc shadows copied between components.
---

# Shadow Elevation Tokens

Generates a numbered box-shadow scale from one base shadow: each level doubles the offset and
blur and deepens the alpha on a fixed curve, capped so the deepest level stays believable. Output
is CSS custom properties ready to paste into a `:root` block.

## When to use

- Starting a design system and wanting shadows that relate to each other.
- Replacing a dozen hand-tuned `box-shadow` values with five tokens.
- Matching a new component to the existing elevation language.

Not for: coloured or inset shadows, multi-layer shadows, or drop shadows on text.

## Inputs

- `--base-y`: vertical offset of level 0 in px, default 2.
- `--base-blur`: blur of level 0 in px, default 4.
- `--base-alpha`: alpha of level 0, default 0.15.
- `--levels`: how many levels, default 5.
- `--color`: RGB triplet for the shadow colour, default `0 0 0`.

## Steps

1. **Pick** the smallest shadow you already use (a card at rest).
2. **Run**:

   ```bash
   python3 scripts/shadow_tokens.py --base-y 2 --base-blur 4 --base-alpha 0.15 --levels 5
   ```

3. **Paste** into `:root`, then use `box-shadow: var(--shadow-2)` per component.

## Expected output

```css
:root {
  --shadow-0: 0 2px 4px rgba(0 0 0 / 0.15);
  --shadow-1: 0 4px 8px rgba(0 0 0 / 0.188);
  --shadow-2: 0 8px 16px rgba(0 0 0 / 0.234);
  --shadow-3: 0 16px 32px rgba(0 0 0 / 0.293);
  --shadow-4: 0 32px 64px rgba(0 0 0 / 0.366);
}
```

Exit status: 0 on success, 2 on bad input.

## Worked example

```bash
$ python3 scripts/shadow_tokens.py --base-y 2 --base-blur 4 --base-alpha 0.15 --levels 5
:root {
  --shadow-0: 0 2px 4px rgba(0 0 0 / 0.15);
  --shadow-1: 0 4px 8px rgba(0 0 0 / 0.188);
  --shadow-2: 0 8px 16px rgba(0 0 0 / 0.234);
  --shadow-3: 0 16px 32px rgba(0 0 0 / 0.293);
  --shadow-4: 0 32px 64px rgba(0 0 0 / 0.366);
}
$ echo $?
0
```

A base alpha of 0.5 with five levels hits the cap: the last two levels both print 0.6.

## Failure cases

- **Too many levels**: with eight levels the offset reaches 256 px; keep four or five and
  reserve the top level for modals.
- **Light backgrounds**: a 0.15 base reads grey on white; lower `--base-alpha` to 0.08 for a
  light theme and raise it for dark mode.
- **Alpha above 1**: `--base-alpha 1.5` → exit 2.
- **Zero levels**: `--levels 0` → exit 2.

## Verify

```bash
python3 scripts/shadow_tokens.py --self-test
```

Asserts the doubling of offset and blur, the alpha curve and its 0.6 cap, the CSS format, and
rejection of invalid inputs.
