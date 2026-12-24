---
name: talk-time-budget
description: Use when a talk or video script must fit a time limit and you need per-section spoken runtime.
---

# Talk Time Budget

Estimates how long a talk script takes to deliver by counting words per
markdown heading section, adding a pause per section and a fixed allowance per
code block, and comparing the total against a time limit. It measures the
script, not rehearsal pace — read it aloud once to calibrate.

## When to use

- A conference talk has a hard slot (e.g. 10 minutes) and the draft may be too
  long.
- A recorded explainer or lesson has a target runtime and you want to know how
  many words to cut.
- Checking slide-by-slide pacing before building a deck.
- Deciding whether a demo section fits inside the remaining minutes.

Not for: live audience Q&A, reading speed of code on screen, or scripts in
non-markdown formats. One code block is assumed to take 30 seconds by default;
override it with `--demo-seconds`.

## Inputs

- A markdown script file. Headings (`#`, `##`, `###`) start a new section; any
  text before the first heading is reported as `(intro)`.
- Speaking rate in words per minute (`--wpm`, default 140, a normal speaking
  pace; dense technical talks are closer to 120–130).
- Pause per section in seconds (`--pause`, default 2, for slide changes).
- Demo allowance per fenced code block (`--demo-seconds`, default 30).
- Time limit in minutes (`--limit`), optional.

## Steps

1. Save the script as markdown with one heading per slide or section.
2. Run with the limit: `python3 scripts/talk_time.py talk.md --limit 10`.
3. Read the per-section table and the verdict line. If over, cut or move
   material; the line reports how many words to remove at the current rate.
4. For a dry run, adjust `--wpm` to your actual measured pace (count words in
   one minute of rehearsal).
5. Put live code blocks in fenced blocks so their demo time is counted
   separately from prose; tune `--demo-seconds` to the real demo length.

## Expected output

A table of `Section`, `Words`, `Time` (minutes:seconds) per heading and a
`Total` row, then either a verdict (`Over by ... — cut about N words` /
`Under by ... — room for about N words`) or the estimated runtime when no limit
is given.

## Worked example

`examples/talk.md` has three short sections and one 30-second demo assumed:

```bash
$ python3 scripts/talk_time.py examples/talk.md --limit 5
Section                              Words    Time
Why this talk                           39    0:19
The checklist                           40    0:19
Demo                                     0    0:32
Total                                   79    1:10
Under by 3:50 vs limit 5:00 — room for about 537 words at 140 wpm
```

Each of the two prose sections is 39–40 words (17 seconds) plus a 2-second
slide-change pause, and the demo block gets 30 seconds plus the pause. With a
5-minute slot the script is well under; use `--limit 1` to see the "Over"
branch, which tells you to cut words.

## Failure cases

- **No headings**: the whole script becomes one `(intro)` section and only one
  pause is added — add headings to get per-slide pacing.
- **Fenced code blocks** are excluded from the word count and each block adds
  `--demo-seconds`; inline code is counted as ordinary words.
- **Tables and bullet-only slides** count words as written, but bullet points
  are often spoken slower; treat the estimate as a lower bound for dense
  bullets.
- **Silent demo/pause**: if you plan to show something without speaking, the
  fixed demo allowance may understate it; raise `--demo-seconds`.
- **Front matter** (if the file has YAML front matter) is counted as words;
  keep it out of the script file.
- Empty file produces an empty report, not an error; missing file or `--wpm 0`
  exits 2.

## Verify

```bash
python3 scripts/talk_time.py --self-test
```

The self-test checks section splitting, 140 words at 140 wpm + 2 s pause =
62 s, a code block adding 30 s, the 2:04 vs 2:00 over-limit verdict naming a
10-word cut, empty input, and rejection of a zero speaking rate.
