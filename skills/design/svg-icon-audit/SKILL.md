---
name: svg-icon-audit
description: Use when checking an SVG icon set for inline hazards before using it in a site or component library: viewBox drift, hardcoded colors, ids, external refs.
---

# SVG Icon Audit

An icon folder can look consistent and still break when inlined: 48×48 icons next to
24×24, hardcoded `#ff0000` fills that ignore `currentColor`, gradient `id`s that
collide when two icons sit on the same page, or `<image href>` pointing at a remote
file. This scans every `.svg` in a folder and reports per-file issues plus the
viewBox distribution.

## When to use

- Before adding a vendor or designer icon pack to a component library.
- After exporting a set from Figma/Illustrator and before inlining it into JSX.
- Debugging icons that render the wrong size, wrong color, or conflict with each
  other when inlined.
- Reviewing a PR that adds or edits SVG assets.
- Deciding which icons need a `currentColor` cleanup pass.

Not for: visual quality review, accessibility of the whole UI, or SVG path
optimization (use an optimizer like svgo); it checks structural consistency only.

## Inputs

- A directory containing `.svg` files (non-svg files are ignored).
- Optional `--json` for machine-readable output.

## Steps

1. **Run the audit** on the icon folder:

   ```bash
   python3 scripts/svg_icon_audit.py icons/
   ```

2. **Read each file line**: `ok` or the list of issues:
   - `missing viewBox` — the icon will not scale when inlined.
   - `hardcoded colors: ...` — hex or `rgb()`/`rgba()` values; these break
     `currentColor` theming in dark mode.
   - `ids present (N): collide when inlined` — gradient/clip/mask ids must be prefixed
     or the icons are loaded as separate `<img>`/sprites instead.
   - `external reference ...` — `href` pointing anywhere except `#local`.
   - `unsafe element <script>` / `<foreignObject>` — strip before inlining.
3. **Check the viewBox summary**: icons should share one `viewBox` (e.g. `0 0 24 24`).
   An outlier is usually an export at the wrong artboard size — re-export it.
4. **Fix the cheap wins** in the source files (add viewBox, swap the hex fill for
   `currentColor`, prefix ids), then re-run until `0 file(s) with issues` and exit 0.
   Broken XML files are reported as `parse error` and must be re-exported.

## Expected output

```
badge.svg: viewBox=0 0 48 48 -> hardcoded colors: #ff0000; ids present (1): collide when inlined
card.svg: viewBox=0 0 24 24 -> ok
check.svg: viewBox=0 0 24 24 -> ok
3 file(s), viewBoxes: 0 0 24 24 x2, 0 0 48 48 x1
1 file(s) with issues
```

Exit status: 0 when no file has issues, 1 when any file has issues, 2 when the path is
not a directory.

## Worked example

`examples/icons/` contains two good 24×24 `currentColor` icons and one exported at
48×48 with a red gradient and an `id`:

```bash
$ python3 scripts/svg_icon_audit.py examples/icons/
badge.svg: viewBox=0 0 48 48 -> hardcoded colors: #ff0000; ids present (1): collide when inlined
card.svg: viewBox=0 0 24 24 -> ok
check.svg: viewBox=0 0 24 24 -> ok
3 file(s), viewBoxes: 0 0 24 24 x2, 0 0 48 48 x1
1 file(s) with issues
```

`badge.svg` needs three fixes: re-export at `0 0 24 24`, replace `#ff0000` with
`currentColor`, and drop or prefix `id="g1"`. `card.svg` and `check.svg` already pass.

## Failure cases

- **Nested directories** are not scanned — only `*.svg` at the top level of the given
  folder.
- **Colors written as named CSS keywords** (`fill="red"`, `fill="white"`) are not
  flagged; only hex and `rgb()/rgba()` are detected.
- **`url(#id)` references** are fine locally; only ids themselves are reported, so a
  single-icon file with an id is still flagged as a collision risk.
- **`fill="none"` / `stroke="currentColor"`** are not flagged, correctly.
- **Malformed XML** yields `parse error` with the parser message; other checks are
  skipped for that file.
- **External references** are only checked via `href`/`xlink:href`; CSS `@import` or
  `style` URLs inside `<style>` blocks are not inspected.
- **No `.svg` files** prints `no .svg files found` and exits 0 — verify the path.

## Verify

```bash
python3 scripts/svg_icon_audit.py --self-test
```

Builds a temporary folder with a clean icon, a 48×48 red icon, an id-bearing icon, an
external-reference icon and a broken XML file; asserts each issue category, the
viewBox histogram, issue-file count, rendered summary, and JSON-serializability.
