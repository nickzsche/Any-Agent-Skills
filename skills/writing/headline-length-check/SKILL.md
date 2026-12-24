---
name: headline-length-check
description: Use when you have a batch of headlines or email subject lines and need the ones that are too long, verbless, or listicle-style flagged before publishing.
---

# Headline Length Check

Checks each headline against a character limit, a word limit, the presence of a verb, and whether
it opens with a number word. Prints one line per headline with the reasons it failed.

## When to use

- Reviewing a content calendar's headlines in one pass.
- Trimming email subject lines to fit mobile previews.
- Deciding which of several drafts meets the house style.

Not for: grammar checking, SEO scoring, or A/B test analysis.

## Inputs

- `--headlines`: comma-separated headlines (no commas inside a headline; reword or split first).
- `--max-chars`: character limit, default 60.
- `--max-words`: word limit, default 10.

## Steps

1. **Collect** the headlines in a single comma-separated string.
2. **Run**:

   ```bash
   python3 scripts/headline_check.py --headlines "Cuts cloud costs by a third,Our quarterly results"
   ```

3. **Rewrite** the flagged ones and rerun until every line reads `ok`.

## Expected output

```
[ok] Cuts cloud costs by a third
[FAIL] Our quarterly results
        - no verb found
```

Exit status: 0 when every headline passes, 1 when any fail, 2 on bad input.

## Worked example

```bash
$ python3 scripts/headline_check.py --headlines "Cuts cloud costs by a third,Our quarterly results"
[ok] Cuts cloud costs by a third
[FAIL] Our quarterly results
        - no verb found
$ echo $?
1
```

Adding a verb (`Our quarterly results beat forecasts`) passes.

## Failure cases

- **Verb list is small**: an unusual verb (`unveils`, `ramps`) is not in the list and the
  headline is flagged as verbless; treat that as a prompt to double-check, not a verdict.
- **Commas in headlines**: a headline containing a comma is split in two; replace with a dash.
- **Number word**: `Ten ways...` is flagged as a listicle even when it is exactly what you want;
  ignore that line for listicles.
- **Limits of zero**: `--max-chars 0` → exit 2.

## Verify

```bash
python3 scripts/headline_check.py --self-test
```

Asserts a passing headline, a too-long listicle flagged for all three reasons, a verbless
headline, and a headline with an irregular verb form passing.
