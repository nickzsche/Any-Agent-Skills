---
name: passive-voice-scan
description: Use when English prose such as a changelog, status update or technical post reads flat and you need the passive constructions listed with line numbers and a passive share that can gate a threshold.
---

# Passive Voice Scan

A heuristic scan for "was written", "is reviewed", "are being deployed" style
constructions. It lists each hit with its line and sentence and reports the share of
sentences that contain one, so you can decide whether the draft needs an active-voice
pass. It is a signal, not a grammar checker.

## When to use

- Editing a changelog, incident report or release note that sounds evasive.
- Checking a technical blog draft before publishing.
- Enforcing a style rule such as "under 20% passive" in a pre-commit or CI check.
- Finding the agentless sentences ("mistakes were made") in a postmortem.

Not for: grammatical correctness in general, languages other than English, or cases
where the passive is deliberate (the actor is unknown or unimportant).

## Inputs

- A text file path, or text on stdin.
- `--threshold`: passive share in percent above which the exit status is 1 (default 30).

## Steps

1. **Export plain text**: Markdown is fine; the sentence splitter only needs `.`, `!` or `?`.
2. **Run**:

   ```bash
   python3 scripts/passive_scan.py draft.txt
   ```

3. **Read the hits**: each shows the line, the matched phrase and the sentence.
4. **Rewrite** the listed clauses with a subject: "The report was written by the team"
   becomes "The team wrote the report". Drop agentless passives unless the actor truly
   does not matter.
5. **Rerun** until the share is under the threshold.

## Expected output

For a three-sentence draft with two passives:

```
Sentences: 3
Passive constructions: 2 (66.7% of sentences)
  line 1: "was written" — The report was written by the team.
  line 3: "were made" — Mistakes were made.
Over threshold (30%): rewrite the listed clauses in active voice.
```

Exit status: 0 when the share is at or under the threshold (or with `--self-test`),
1 when it is over.

## Worked example

`draft.txt`:

```
The report was written by the team.
The server crashed at 03:00.
Mistakes were made.
```

```bash
$ python3 scripts/passive_scan.py draft.txt
Sentences: 3
Passive constructions: 2 (66.7% of sentences)
  line 1: "was written" — The report was written by the team.
  line 3: "were made" — Mistakes were made.
Over threshold (30%): rewrite the listed clauses in active voice.
$ echo $?
1
```

Rewrite to "The team wrote the report." and "The on-call engineer deployed the bad
config." and the share drops to 0%, exit 0.

## Failure cases

- **False positives**: "The wall is red" is not passive but a participle-shaped adjective
  after "is" can match; "She is interested in art" matches `is interested`. Read the hits,
  do not auto-rewrite.
- **Missed passives**: "The feature got shipped" (get-passive) and "The task remains
  unfinished" are not matched.
- **Line numbers are approximate**: a sentence spanning lines is attributed to its first line.
- **Headings and code**: code blocks with `is` and a past-tense word produce noise; scan
  prose files, not source.
- **Threshold 0**: every document with one passive fails; use a realistic share.

## Verify

```bash
python3 scripts/passive_scan.py --self-test
```

Asserts 7 sentences in the sample, exactly the phrases "was written", "is reviewed" and
"are being deployed" in order, the line and sentence of the third hit, and no hits for a
fully active sentence.
