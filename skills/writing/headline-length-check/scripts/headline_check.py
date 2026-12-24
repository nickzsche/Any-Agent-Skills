#!/usr/bin/env python3
"""Check headlines against length and readability targets.

Usage:
  python3 headline_check.py --headlines "Ten ways to cut your cloud bill today,Our quarterly results"
  python3 headline_check.py --headlines "..." --max-chars 60 --max-words 8
  python3 headline_check.py --self-test

Flags headlines over the character or word limit, ones with no verb, and ones that start with
a number word. Exit 0 when all pass, 1 when any fail, 2 on bad input.
"""
from __future__ import annotations

import argparse
import re
import sys

VERB_RE = re.compile(r"\b(is|are|was|were|be|been|being|has|have|had|do|does|did|will|can|could|should|may|might|"
                     r"cuts?|cutting|saves?|saving|boosts?|boosting|drops?|dropping|fails?|failing|wins?|winning|"
                     r"loses?|losing|shows?|showing|means?|makes?|making|takes?|taking|gives?|giving|"
                     r"beats?|beating|ships?|shipping|launches?|launching|hires?|hiring|cuts|raises?|raising)\b", re.I)
NUMBER_WORD_RE = re.compile(r"^(one|two|three|four|five|six|seven|eight|nine|ten|\d+)\b", re.I)


def check(text: str, max_chars: int, max_words: int) -> list[str]:
    problems = []
    words = text.split()
    if len(text) > max_chars:
        problems.append(f"{len(text)} chars > {max_chars}")
    if len(words) > max_words:
        problems.append(f"{len(words)} words > {max_words}")
    if not VERB_RE.search(text):
        problems.append("no verb found")
    if NUMBER_WORD_RE.match(text):
        problems.append("starts with a number word (listicle)")
    return problems


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--headlines", help="comma-separated headlines")
    ap.add_argument("--max-chars", type=int, default=60)
    ap.add_argument("--max-words", type=int, default=10)
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if not args.headlines:
        ap.error("--headlines is required")
    if args.max_chars < 1 or args.max_words < 1:
        print("error: limits must be >= 1", file=sys.stderr)
        return 2
    rc = 0
    for h in args.headlines.split(","):
        h = h.strip()
        problems = check(h, args.max_chars, args.max_words)
        status = "FAIL" if problems else "ok"
        print(f"[{status}] {h}")
        for p in problems:
            print(f"        - {p}")
        rc = rc or bool(problems)
    return rc


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    assert check("Cuts cloud costs by a third", 60, 10) == []
    p = check("Ten ways to cut your cloud bill today and save money every single month", 60, 10)
    assert any("chars" in x for x in p) and any("words" in x for x in p), p
    assert any("listicle" in x for x in p), p
    assert check("Our quarterly results", 60, 10) == ["no verb found"]
    assert check("Team ships weekly", 60, 10) == []
    print("self-test OK")
    return 0


def _file_error(e: OSError, out=None) -> int:
    """One line `error: <file>: <reason>`; return exit code 2."""
    import sys
    print(f"error: {getattr(e, 'filename', None) or e}: {e.strerror or e}",
          file=out if out is not None else sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except OSError as e:
        raise SystemExit(_file_error(e))
