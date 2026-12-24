---
name: reading-time-estimate
description: Use when a markdown article or talk draft needs a word count plus reading and speaking time, with code blocks counted separately.
---

# Reading Time Estimate

Counts prose words, code-block words and headings in a markdown or plain-text
draft, then converts the prose count into a reading time (default 238 wpm)
and a speaking time (default 150 wpm). It measures length; it does not judge
quality or adjust for difficulty.

## When to use

- Adding an accurate "N min read" badge to a blog post.
- Checking a conference talk fits its 10-minute slot.
- Comparing two drafts by length before editing.

Not for: slide decks (count slides, not words) or scripts with pauses and
demos — subtract the demo time yourself.

## Inputs

A markdown or text file (or stdin). `--wpm` reading speed (default 238,
Brysbaert's silent-reading meta-analysis), `--speech-wpm` speaking rate
(default 150). `--json` for machine output.

## Steps

1. Run `python3 scripts/reading_time.py draft.md`.
2. Compare the `Speaking` line against the slot length; a 10-minute slot
   means at most ~1400 spoken words.
3. For a talk, subtract time for demos and questions from the slot before
   comparing.

## Expected output

Word count (prose, with code words in parentheses), heading count, then
reading and speaking times as rounded labels with exact minutes.

## Worked example

`examples/notes.md`:

```bash
$ python3 scripts/reading_time.py examples/notes.md
Words 12  (+2 in code)  headings 1
Reading <1 min  (0.05 min at 238 wpm)
Speaking <1 min  (0.08 min at 150 wpm)
```

## Failure cases

- **Code-heavy documents**: code words are reported separately and excluded
   from the prose time; readers skim code slower, so add time manually.
- **Non-Latin scripts**: the word regex covers Latin letters; CJK text needs a
   character-based count — adjust `--wpm` or extend the regex.
- **Tables and lists** are counted as prose, which is reasonable for reading
   and slightly generous for speaking.
- **Unclosed code fence** counts everything after it as code.

## Verify

```bash
python3 scripts/reading_time.py --self-test
```

The self-test checks heading and code separation on a small sample and the
2-minute / 3-minute labels on a 476-word text.
