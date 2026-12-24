---
name: font-fallback-metrics
description: Use when text jumps while a web font loads (layout shift, CLS from font-display swap), when a fallback @font-face needs size-adjust and ascent-override values, or when a font sits higher or lower on Windows than on a Mac.
---

# Font Fallback Metrics

Calculates a fallback `@font-face` from the two font files, so that the text has the same width and line
height before and after the web font loads. The traps:

- **`xAvgCharWidth` is the wrong width.** It is the average over all glyphs in the file, with box drawing and
  symbols. For DejaVu Sans against Liberation Sans it gives 87 %, real text needs 114 %: the wrong direction.
- **The overrides are multiplied by `size-adjust`.** An ascent of 96 % with `size-adjust: 106.2%` must be
  written as 90.4 %. With 96 % the line box gets too high.
- **A font has three sets of vertical metrics.** macOS and Linux take `hhea`, Windows takes `usWin`, and all
  take `sTypo` if bit 7 of `fsSelection` is set. A fallback fitted on a Mac can still shift on Windows.
- **`local()` wants the full or PostScript name of one installed font.** `local("sans-serif")` never matches,
  and if no name matches, the browser skips the whole rule without a message.
- **A "latin" subset has no `ğ`, `ł` or `ő`.** These letters come from the fallback for ever, not only
  during loading.

## When to use

- Lighthouse or field data shows layout shift from fonts, or `font-display: swap` makes the text jump.
- You need override values for a framework or a hand-written `@font-face`.
- A button label is centred on one system and too high on another.

Not for: the choice of a font that looks similar, layout shift from images or ads, or pages that use
`font-display: optional` (no swap, so no shift).

## Inputs

- The web font as `.ttf`, `.otf` or `.woff`, the same file that the page loads. For `.woff2` first run
  `fonttools ttLib.woff2 decompress brand.woff2` (Python packages `fonttools` and `brotli`).
- The file of the fallback font. Arial, Times New Roman and Courier New have the same widths as Liberation
  Sans, Serif and Mono, so on Linux use those files with `--local Arial`.
- `--text FILE`: UTF-8 text from the real page. Letter frequency depends on the language; without the option
  an English sample is used.
- `--family` for the CSS name, `--local` (repeatable) for `local()` names, `--json`.

## Steps

1. Look in the CSS or the network panel for the fonts above the fold. Each weight and style is its own file
   and needs its own run.
2. Copy some paragraphs from the page into a text file and run the tool with the web font and the fallback.
3. Read the warnings:

   | Warning | Action |
   |---|---|
   | `another line box on Windows` | Add the values from the line `web font overrides` to the `@font-face` of the web font |
   | `not in the web font` | Load the missing subset (often `latin-ext`), or accept mixed letters |
   | `variable font` | Make a static file: `fonttools varLib.instancer brand.ttf wght=700`, and run again |
   | `weights differ` | Take the bold file of the fallback, with `--local "Arial Bold"` |

4. Paste the `@font-face` block and put the new family directly after the web font in `font-family`.
5. Make one block per fallback system: Arial for Windows and macOS, Roboto for Android. Give each its own
   family name and list them one after the other, because each needs its own numbers.
6. Test in the browser (see Verify).

## Expected output

A CSS block, then the line box of the web font per system, the largest error for a single word, and the
warnings. Exit code 0, or 1 if there is a warning, 2 if a file cannot be read.

## Worked example

`examples/brand.woff` and `examples/system.ttf` are small made-up fonts whose letters are rectangles.
`examples/article.txt` is a Turkish paragraph:

```bash
$ python3 scripts/font_fallback.py --text examples/article.txt examples/brand.woff examples/system.ttf
/* Quarry Sans -> Plain System */
@font-face {
  font-family: "Quarry Sans Fallback";
  src: local("Plain System"), local("PlainSystem-Regular");
  size-adjust: 106.2%;
  ascent-override: 90.4%;
  descent-override: 24.48%;
  line-gap-override: 0%;
}
/* use: font-family: "Quarry Sans", "Quarry Sans Fallback", sans-serif; */
/* web font overrides: ascent-override: 96%; descent-override: 26%; line-gap-override: 0%; */

web font on macOS, Linux, Android: ascent 0.960, descent 0.260, gap 0.000, line-height normal 1.220
web font on Windows: ascent 1.120, descent 0.340, gap 0.000, line-height normal 1.460
after size-adjust, words are -3.1% (getirir.) to -0.4% (Sabah) off; the whole text fits exactly
xAvgCharWidth alone would give size-adjust 75.77%
warning: the web font has another line box on Windows (1.460 em) than elsewhere (1.220 em): put the web font overrides below into its own @font-face too
warning: not in the web font, the browser takes them from the fallback: ğ ı ş
```

How to read it:

- **`ascent-override` is 90.4 %, not 96 %:** 96 / 1.062 = 90.4.
- **On Windows the web font itself is 20 % higher** (1.460 against 1.220). Without the overrides in its own
  `@font-face`, the fallback fits everywhere except there.
- **`ğ ı ş` are missing.** The page needs the extended subset too. Then run the tool again with that file.
- Single words are up to 3 % narrower, so a line can still break at another place now and then.

## Failure cases

- **`WOFF2 needs a Brotli decoder`.** Python has none in the standard library. Convert the file as shown in
  Inputs.
- **The CSS has no effect.** The `local()` name does not match on that system. Look up the full name with
  `fc-list` or in Font Book, and list the full name and the PostScript name.
- **The height fits, but the text still wraps differently.** Look at the word error. Over about 5 % the two
  fonts are too different; try another fallback. `letter-spacing` on the text acts on both fonts and changes
  nothing here.
- **The baseline moves by 1 px.** Browsers round ascent and descent to whole pixels. That cannot be avoided.
- **No change in an older Safari.** `size-adjust` works from Safari 17, the three overrides only from 27.3.
  Set a fixed `line-height` on the text, so that the height is stable there too.
- **`damaged font file` or `not a TrueType, OpenType or WOFF font`.** Often the download is an HTML error
  page. Check with `file brand.woff`.

## Verify

```bash
$ python3 scripts/font_fallback.py --self-test
self-test ok
```

The formula was measured in Chrome 158 with five font pairs (the example, DejaVu and Liberation, one font
with bit 7). In all five the height and the number of lines in a 320 px column were equal, and the width
differed by less than 0.1 %. With the overrides not divided by `size-adjust`, the height was wrong in all
five. The font reader gives the same values as fontTools for 439 installed fonts.

On your page, block the web font in the network panel and take a screenshot, then allow it and take another.
Headline and paragraphs must have the same number of lines and the same height, and the Performance panel must
show no layout shift at the moment of the swap.
