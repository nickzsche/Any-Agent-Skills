---
name: weasel-word-scan
description: Use when a draft is padded with filler words, hedges or cliche phrases and you want line numbers and concrete replacements before editing.
---

# Weasel Word Scan

"Tighten this up" is not actionable. This scans prose for hedges (`very`, `really`,
`just`), padded phrases (`in order to`, `due to the fact that`) and cliches
(`game-changer`, `leverage`, `seamless`), prints the line number and a suggested
replacement for each, and reports density per word count so the before/after is
measurable.

## When to use

- Editing a README, release note, proposal or blog draft before publishing.
- Checking whether a "let's punch this up" pass actually removed filler.
- Reviewing marketing or landing-page copy for empty intensifiers.
- Teaching a writer which words they overuse.
- Pre-commit scan on docs in a repo (exit 1 on hits).

Not for: grammar, spelling, passive voice or sentence length — see
`sentence-clarity-scan` for those. Also not for fiction dialogue where fragments and
intensifiers are deliberate.

## Inputs

- Path to a UTF-8 text/Markdown file.
- Optional `--json` for machine-readable output.
- Optional `--all` to print every matching line (default shows the first 20 lines).

Skipped content: fenced code blocks (```` ``` ```` / `~~~`), inline URLs and Markdown
link targets.

## Steps

1. **Run the scan**:

   ```bash
   python3 scripts/weasel_word_scan.py draft.md
   ```

2. **Read each line**: `line N: term -> suggestion`; repeated terms show `xN`. Phrases
   map to a replacement (`in order to -> to`, `leverage -> use`) or `(cut)`.
3. **Edit the worst lines first** — the tool prints lines in document order; start with
   lines that have several hits. Apply the replacement, then re-scan.
4. **Judge false positives**: `just`, `simple`, `deep dive` can be literal ("just
   before the deadline", "a deep dive into the lake"). `(cut)` is a default, not a rule.
5. **Compare density** before and after; under ~1% reads clean for most technical prose.
   Exit code 1 on the first run is expected until hits are zero.

## Expected output

```
line 3: very -> (cut); really -> (cut); just -> (cut); it is important to note that -> note that
line 5: basically -> (cut); in order to -> to; game-changer -> (cut); deep dive -> analysis
8 hit(s) in 36 words (22.2%)
```

Exit status: 0 when no hits remain, 1 when hits exist, 2 on unreadable files.

## Worked example

`examples/draft.md` has filler on two prose lines plus a code fence and two URLs:

```bash
$ python3 scripts/weasel_word_scan.py examples/draft.md
line 3: very -> (cut); really -> (cut); just -> (cut); it is important to note that -> note that
line 5: basically -> (cut); in order to -> to; game-changer -> (cut); deep dive -> analysis
8 hit(s) in 36 words (22.2%)
```

The code block and the URLs (`https://example.com/very/just`, `robust`) are ignored.
A cleaned version is "The cache is fast. To cut latency we profiled the slow query."
— rescanning it prints `Clean:` and exits 0.

## Failure cases

- **Code blocks**: only fenced blocks (lines starting with ``` or ~~~) are skipped;
  indented code blocks and inline backticks are scanned.
- **URLs**: bare URLs and `[text](url)` targets are stripped, but link *text* is
  scanned (so `[robust design](...)` flags `robust`).
- **Literal senses** ("just in time", "a deep dive into the lake") are flagged anyway;
  the tool has no semantic judgment.
- **Word boundaries**: `very` matches "very" but not "every" or "severity"; hyphenated
  forms like `well-known` stay whole.
- **Case**: matching is case-insensitive for all terms.
- **Non-English prose**: only English terms are in the list.

## Verify

```bash
python3 scripts/weasel_word_scan.py --self-test
```

Asserts hedge and phrase detection with counts, code fence and URL exclusion, word and
density math, clean-text rendering, JSON round-trip and suggestion mapping
(`leverage -> use`).
