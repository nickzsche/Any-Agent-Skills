#!/usr/bin/env python3
"""Score a Wordle guess against the remaining answer list.

Feedback per letter: g = green (exact), y = yellow (present elsewhere), . = grey.

Usage:
  python3 guess_score.py --answers examples/answers.txt --guess crane
  python3 guess_score.py --answers examples/answers.txt --last slate --feedback ..gy. --guess crate
"""
from __future__ import annotations

import argparse
from collections import Counter


def feedback(answer: str, guess: str) -> str:
    """Wordle rules: greens fixed first, yellows limited by remaining count."""
    out = ["."] * len(guess)
    a: list[str | None] = list(answer)
    for i, ch in enumerate(guess):
        if a[i] == ch:
            out[i] = "g"
            a[i] = None
    for i, ch in enumerate(guess):
        if out[i] == "." and ch in a:
            out[i] = "y"
            a[a.index(ch)] = None
    return "".join(out)


def filter_answers(answers: list[str], last: str, fb: str) -> list[str]:
    return [w for w in answers if feedback(w, last) == fb]


def score(answers: list[str], guess: str) -> dict:
    groups = Counter(feedback(w, guess) for w in answers)
    n = len(answers)
    expected = sum(c * c for c in groups.values()) / n
    return {
        "remaining": n,
        "guess": guess,
        "patterns": len(groups),
        "expected_left": expected,
        "worst_left": max(groups.values()),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--answers", required=True)
    ap.add_argument("--guess", required=True)
    ap.add_argument("--last", help="previous guess to apply feedback for first")
    ap.add_argument("--feedback", help="feedback pattern for --last, e.g. ..gy.")
    ap.add_argument("--top", type=int, default=10, help="rank all remaining words (default 10)")
    a = ap.parse_args()
    words = [w.strip().lower() for w in open(a.answers) if w.strip()]
    if a.last and a.feedback:
        if len(a.feedback) != len(a.last):
            raise SystemExit("feedback length must match --last")
        words = filter_answers(words, a.last, a.feedback)
    r = score(words, a.guess)
    print(f"{len(words)} words remain; guess '{a.guess}' splits them into {r['patterns']} patterns")
    print(f"expected remaining  {r['expected_left']:.2f}")
    print(f"worst pattern       {r['worst_left']} words")
    ranked = sorted((score(words, w)["expected_left"], w) for w in words)[: a.top]
    print("best next guesses from the remaining list (expected words left):")
    for e, w in ranked:
        print(f"  {w}  {e:.2f}")
    return 0


def _self_test() -> None:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    assert feedback("crane", "crane") == "ggggg"
    assert feedback("speed", "erase") == "y..yy", feedback("speed", "erase")
    assert feedback("abbey", "babes") == "yygg.", feedback("abbey", "babes")
    assert feedback("abbey", "kebab") == ".ygyy"  # only one 'b' left after the green one is spent
    words = ["crane", "slate", "crate", "trace", "irate"]
    assert filter_answers(words, "slate", "..ggg") == ["crate", "irate"]
    r = score(words, "crate")
    assert r["remaining"] == 5 and r["patterns"] == 5 and r["expected_left"] == 1.0, r
    print("self-test ok")


def _file_error(e: OSError, out=None) -> int:
    """One line `error: <file>: <reason>`; return exit code 2."""
    import sys
    print(f"error: {getattr(e, 'filename', None) or e}: {e.strerror or e}",
          file=out if out is not None else sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        import sys

        if "--self-test" in sys.argv:
            _self_test()
        else:
            raise SystemExit(main())
    except OSError as e:
        raise SystemExit(_file_error(e))
