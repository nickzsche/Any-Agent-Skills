---
name: quiz-shuffle-copies
description: Use when you need multiple shuffled copies of a multiple-choice quiz with per-copy answer keys from a CSV of questions.
---

# Quiz Shuffle Copies

Turns a CSV of questions (one correct answer plus up to three wrong ones)
into one or more quiz copies with the choices shuffled differently per copy
and an answer key per copy. Same seed always gives the same shuffle, so a
copy can be regenerated. It formats and shuffles; it does not grade.

## When to use

- Printing two or three versions of a classroom quiz to discourage copying.
- Generating a reproducible practice quiz from a question bank.
- Producing a markdown quiz for an LMS import or a chat message.

Not for: grading answers or tracking student scores.

## Inputs

CSV with columns `question,answer,wrong1[,wrong2[,wrong3]]` — the correct
answer goes in `answer` and is shuffled in with the rest. `--seed` sets the
first copy's shuffle (default 1); `--copies N` makes N copies with seeds
seed, seed+1, … `--format md` prints markdown with checkbox lists;
`--json` for machine output.

## Steps

1. Write the questions in CSV; 2–4 choices per question, any order.
2. Run `python3 scripts/quiz_shuffle.py quiz.csv --seed 7 --copies 2`.
3. Print each copy separately; keep the `Key:` line for yourself.
4. To regenerate an identical copy later, reuse the same seed.

## Expected output

For each copy: a title with its seed, numbered questions with lettered
choices, and a `Key: 1.C 2.D ...` line.

## Worked example

`examples/quiz.csv`:

```csv
question,answer,wrong1,wrong2,wrong3
Capital of France?,Paris,Lyon,Marseille,Nice
2+2?,4,3,5,6
```

```bash
$ python3 scripts/quiz_shuffle.py examples/quiz.csv --seed 7
Quiz (seed 7)
1. Capital of France?
   A. Nice
   B. Lyon
   C. Paris
   D. Marseille
2. 2+2?
   A. 3
   B. 5
   C. 6
   D. 4
Key: 1.C 2.D
```

## Failure cases

- **Missing `question` or `answer` columns** exits 2.
- **Only one choice** (no wrong answers): the question still prints but is
   trivially self-evident; add at least one wrong answer.
- **Duplicate choices** (wrong1 equals the answer) make the key ambiguous —
   the first matching letter is used; de-duplicate the CSV.
- **Different seeds, same order** can happen by chance with two choices;
   use three or more choices for meaningful shuffles.

## Verify

```bash
python3 scripts/quiz_shuffle.py --self-test
```

The self-test checks that answers land on valid letters, that different seeds
reorder choices, that the same seed is reproducible, and that a question
with fewer wrong answers still builds.
