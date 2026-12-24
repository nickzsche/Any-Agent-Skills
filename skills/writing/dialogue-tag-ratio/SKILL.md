---
name: dialogue-tag-ratio
description: Use when fiction dialogue needs a count of speech-verb tags so over-tagged lines can be replaced with action beats.
---

# Dialogue Tag Ratio

Counts dialogue paragraphs in a manuscript and how many rely on a speech verb
(said, asked, whispered…). It does not judge whether a tag is wrong — a tag that
clarifies the speaker is fine; the metric only shows the density.

## When to use

- An editor says the dialogue feels "talky" or over-attributed.
- You want a before/after number after a revision pass.
- Checking one chapter against the rest of the book for consistency.

Not for: screenplay format (no quotation marks) or non-English manuscripts —
the verb list is English.

## Inputs

- Path to a UTF-8 text file (or stdin). Paragraphs are separated by blank lines.
- `--threshold` tagged percentage above which to warn, default 70.
- Optional `--json`.

## Steps

1. Export the chapter as plain text with blank lines between paragraphs.
2. Run the script on the file.
3. If the result is above the threshold, open the `most common` list and
   replace the top verbs with action beats where the speaker is already clear.
4. Re-run; aim for the band you set, not for zero.

## Expected output

A summary line with dialogue paragraphs, tagged count and percentage, the five
most frequent tags, and a `fine` or `WARN` verdict.

## Worked example

```bash
$ python3 scripts/dialogue_tags.py examples/scene.txt
5 dialogue paragraphs out of 6; 2 (40.0%) use a speech verb
most common: asked x1, said x1
fine - most lines carry no tag
```

Two of the five dialogue paragraphs carry a tag (40 %), under the 70 %
threshold; the last line has a quote but no speech verb. A chapter
that reads `85.0%` would print `WARN` and list the verbs to thin out.

## Failure cases

- **No quotation marks** (screenplay, or single-quote convention) counts zero
  dialogue; add the characters you use to the `QUOTE` regex.
- **A quoted word in narration** ("the 'OK' light") is counted as dialogue;
  remove stray quotes or accept the small error.
- **Empty input** prints `0 dialogue paragraphs` and `0.0%` — not an error.
- **Threshold above 100** never warns; the threshold is a percentage.

## Verify

```bash
python3 scripts/dialogue_tags.py --self-test
```

Checks paragraph and dialogue counts on a five-paragraph sample, the tagged
percentage, the no-dialogue case and the most-common list.
