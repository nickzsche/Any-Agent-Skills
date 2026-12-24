---
name: wordle-elimination-score
description: Use when ranking Wordle guesses by how many candidate answers each feedback pattern leaves.
---

# Wordle Elimination Score

Filters a Wordle answer list by the last guess and its coloured feedback, then
ranks every remaining candidate by expected words left after guessing it. It
is for solving and analysing the game; it does not play automatically, use a
large dictionary outside the answer list, or model the hard-mode constraint
that guesses must be valid words.

## When to use

- You have played `slate`, got a pattern, and want the most informative next
  guess from the words that are still possible.
- Checking whether a guess was efficient (expected words left close to 1).
- Building a teaching example of information-theoretic guessing.

Not for: other word puzzles with different feedback rules, or exhaustive
optimal-opener search over the full ~13 k guess list (slow in pure Python).

## Inputs

- `--answers` path to a newline-separated list of five-letter answers.
- `--guess` word to evaluate and to rank against (required).
- `--last` and `--feedback` optional: apply the previous guess's feedback
  before scoring. Feedback letters: `g` green, `y` yellow, `.` grey.
- `--top` number of ranked guesses to print, default 10.

## Steps

1. Keep a file of candidate answers (start with the full answer list; the
   bundled `examples/answers.txt` is a 10-word toy list).
2. After each guess, pass `--last` and the coloured pattern, e.g.
   `--feedback ..ggg`.
3. Read `expected remaining` — lower is better; `worst pattern` is the
   largest bucket if the guess is unlucky.
4. Pick from the ranked list; repeat with the new feedback until one word
   remains.

## Expected output

Number of candidates, how many distinct patterns the guess produces, the
expected and worst-case words left, and the top-ranked next guesses.

## Worked example

```bash
$ python3 scripts/guess_score.py --answers examples/answers.txt \
      --last slate --feedback ..ggg --guess crate --top 3
2 words remain; guess 'crate' splits them into 2 patterns
expected remaining  1.00
worst pattern       1 words
best next guesses from the remaining list (expected words left):
  crate  1.00
  irate  1.00
```

After `slate` returns `..ggg`, only `crate` and `irate` are still possible;
either guess resolves the game on the next turn. On a 10-word list an opener
like `crate` already splits the candidates into several patterns, so the
expected words left drops well below the starting count.

## Failure cases

- **Feedback length does not match `--last`** exits with an error message.
- **Duplicate letters**: Wordle caps yellows by the count left after greens
  (`abbey` vs `kebab` → `.ygyy`, the second `b` is grey). A naive
  "letter in word" check over-marks yellows and filters out the real answer.
- **Answer file has uppercase or trailing whitespace**: words are lowercased
  and stripped on load, but a non-five-letter entry will simply never match
  a five-letter pattern.
- **Tiny answer lists** make every guess look equally good; use the real
  answer list for meaningful rankings.

## Verify

```bash
python3 scripts/guess_score.py --self-test
```

Checks green/yellow/grey marking including the duplicate-letter cap,
filtering by a feedback pattern, and the pattern count of `crate` against a
five-word list.
