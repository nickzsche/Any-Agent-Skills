---
name: alt-text-audit
description: Use when images in markdown or HTML docs need an accessibility check for missing, empty or unhelpful alt text.
---

# Alt Text Audit

Scans markdown images and HTML `<img>` tags for alt-text problems: missing alt
attributes, filename-like alt text, redundant "image of ..." prefixes, and alt
text longer than 125 characters. It flags candidates for a human to rewrite
and cannot judge whether alt text is accurate — that requires looking at the
image.

## When to use

- Before publishing a docs site, README, blog post or marketing page, to catch
  images screen readers cannot describe.
- Auditing a repo's markdown after a content migration or bulk upload.
- Reviewing a documentation PR for accessibility basics.
- Cleaning up CMS HTML where editors pasted `<img>` without alt.

Not for: checking contrast, reading order, captions, or whether the alt
actually describes the picture. It does not fetch images to look at them, and
it does not inspect CSS background images or `<picture>`/`<source>` fallbacks.

## Inputs

- Markdown (`.md`, `.markdown`) and HTML (`.html`, `.htm`) files, or
  directories searched recursively.
- `--json` for structured findings.

## Steps

1. Run over the docs directory or specific files:
   `python3 scripts/alt_text_audit.py docs/`.
2. For each finding:
   - `missing-alt` (HTML): add `alt="..."` describing the image's purpose.
   - `filename-alt`: replace `IMG_2043.JPG` with what the image shows.
   - `redundant-prefix`: drop "Image of" / "Picture of" / "Screenshot of" and
     lead with the content.
   - `too-long`: trim to ≤125 characters; move detail into the caption or body.
3. Empty alt (`alt=""` or `![]()`) is counted as decorative and not flagged —
   confirm each one really is decorative; if it conveys information, write alt.
4. Rewrite and re-run until the report shows 0 findings (exit 0).

## Expected output

`file:line  kind  message` per finding, then
`N finding(s), I image(s), D decorative, across F file(s)`. JSON returns
`findings`, `images`, `decorative`, `files`.

## Worked example

`examples/page.md` and `examples/page.html` together contain seven images:

```bash
$ python3 scripts/alt_text_audit.py examples/page.md examples/page.html
examples/page.md:5  filename-alt     alt looks like a filename: "IMG_2043.JPG"
examples/page.md:6  redundant-prefix alt starts with a redundant prefix: "Image of the dashboard"
examples/page.html:1  missing-alt      missing alt attribute
3 finding(s), 7 image(s), 2 decorative, across 2 file(s)
```

The good alt on `chart.png` ("Monthly sales bar chart") and on the HTML logo
pass; `![](spacer.png)` and `alt=""` on the divider are counted as decorative.
Exit code is 1; fixing the three findings brings it to 0.

## Failure cases

- **Alt text that describes the wrong thing** passes all checks — only a human
  (or a vision model) can catch that. Open flagged-in-nothing pages once.
- **Multiline HTML `<img>` tags** split across lines are not matched; most
  templates emit single-line tags, and a `<img` on one line with `>` on another
  will be missed.
- **Markdown reference-style images** (`![alt][id]` with a separate link
  definition) are not matched; only inline `![alt](src)` syntax is checked.
- **Inline HTML in markdown** is checked by the HTML rule (both regexes run on
  every line), so `<img>` inside a `.md` file is covered.
- **Non-English alt text** is fine — length and prefix checks are language
  agnostic, but the redundant-prefix list is English-only.
- Unknown paths exit 2; no matching files exits 2.

## Verify

```bash
python3 scripts/alt_text_audit.py --self-test
```

The self-test builds temporary markdown and HTML files with a good image, an
empty/decorative image, a filename alt, a redundant prefix, an over-long alt
and an HTML image missing alt; it asserts the finding kinds, counts, decorative
counts and line numbers.
