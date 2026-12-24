#!/usr/bin/env python3
"""Estimate word count and reading/speaking time for a markdown or text draft.

Usage:
  python3 reading_time.py draft.md [--wpm 238] [--speech-wpm 150] [--json]
  python3 reading_time.py --self-test

Reading wpm 238 (Marc Brysbaert's meta-analysis), speaking 150 wpm.
Headings count as words; code blocks are counted separately and reported.
"""
from __future__ import annotations

import argparse
import json
import re
import sys

WORD = re.compile(r"[A-Za-z0-9À-ÿ'\-]+")


def count(text: str) -> dict:
    prose, code, heads = [], [], 0
    in_code = False
    for line in text.splitlines():
        if line.strip().startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            code.append(line)
            continue
        if re.match(r"^#{1,6}\s", line):
            heads += 1
        prose.append(line)
    pw = len(WORD.findall("\n".join(prose)))
    cw = len(WORD.findall("\n".join(code)))
    return {"words": pw, "code_words": cw, "headings": heads,
            "chars": len("\n".join(prose))}


def times(c: dict, wpm: float, speech_wpm: float) -> dict:
    read_min = c["words"] / wpm
    speech_min = c["words"] / speech_wpm
    return {**c, "read_minutes": round(read_min, 2), "speech_minutes": round(speech_min, 2),
            "read_label": _label(read_min), "speech_label": _label(speech_min)}


def _label(m: float) -> str:
    if m < 1:
        return "<1 min"
    return f"{int(m + 0.5)} min" if m >= 1 else ""


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file", nargs="?")
    ap.add_argument("--wpm", type=float, default=238)
    ap.add_argument("--speech-wpm", type=float, default=150)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if args.self_test:
        text = "# Title\n\nFive words here now.\n\n```\nprint('code')\n```\n"
        r = times(count(text), 238, 150)
        assert r["words"] == 5 and r["headings"] == 1, r  # Title + four prose words
        assert r["code_words"] == 2, r
        assert r["read_label"] == "<1 min" and r["speech_label"] == "<1 min", r
        long = " ".join(["word"] * 476)
        r = times(count(long), 238, 150)
        assert r["read_minutes"] == 2.0 and r["read_label"] == "2 min", r
        assert r["speech_label"] == "3 min", r  # 476/150 = 3.17
        print("self-test ok")
        return 0

    try:
        text = open(args.file).read() if args.file else sys.stdin.read()
    except Exception as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    r = times(count(text), args.wpm, args.speech_wpm)
    if args.json:
        print(json.dumps(r, indent=2))
        return 0
    print(f"Words {r['words']}  (+{r['code_words']} in code)  headings {r['headings']}")
    print(f"Reading {r['read_label']}  ({r['read_minutes']} min at {args.wpm:g} wpm)")
    print(f"Speaking {r['speech_label']}  ({r['speech_minutes']} min at {args.speech_wpm:g} wpm)")
    return 0


def _file_error(e: OSError, out=None) -> int:
    """One line `error: <file>: <reason>`; return exit code 2."""
    import sys
    print(f"error: {getattr(e, 'filename', None) or e}: {e.strerror or e}",
          file=out if out is not None else sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except OSError as e:
        raise SystemExit(_file_error(e))
