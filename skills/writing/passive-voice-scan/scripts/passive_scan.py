#!/usr/bin/env python3
"""Heuristic scan for passive-voice constructions in English prose.

Usage:
  python3 passive_scan.py draft.txt [--threshold 30]
  cat draft.txt | python3 passive_scan.py
  python3 passive_scan.py --self-test

Reports sentence count, passive matches with line numbers and the passive share.
Exit 0 normally, 1 when the share exceeds --threshold.
"""
from __future__ import annotations

import argparse
import re
import sys

AUX = r"\b(?:(?:am|is|are|was|were|'s|'re)\s+)?(?:be\s+)?(?:being\s+)?(?:am|is|are|was|were|be|been|being|'s|'re)\b"
PART = r"(\w{2,}(?:ed|en)|built|done|made|shown|known|written|taken|given|born|held|kept|lost|sent|told|sold|found|paid|put|cut|set|run|read|brought|thought|caught|taught|left|felt|meant|understood|run)\b"
PAT = re.compile(AUX + r"\s+(?:\w+ly\s+)?" + PART, re.IGNORECASE)
SENT_END = re.compile(r"[.!?]+(?:\s+|$)")


def sentences(text: str) -> list[tuple[int, str]]:
    out, pos = [], 0
    for m in SENT_END.finditer(text):
        s = text[pos:m.end()].strip()
        if s:
            out.append((text.count("\n", 0, pos) + 1, s))
        pos = m.end()
    tail = text[pos:].strip()
    if tail:
        out.append((text.count("\n", 0, pos) + 1, tail))
    return out


def scan(text: str) -> dict:
    sents = sentences(text)
    hits = []
    for line, s in sents:
        for m in PAT.finditer(s):
            hits.append({"line": line, "phrase": m.group(0), "sentence": s})
    return {"sentences": len(sents), "hits": hits}


def render(r: dict, threshold: float) -> str:
    share = 100 * len(r["hits"]) / r["sentences"] if r["sentences"] else 0.0
    lines = [f"Sentences: {r['sentences']}", f"Passive constructions: {len(r['hits'])} ({share:.1f}% of sentences)"]
    for h in r["hits"]:
        s = h["sentence"] if len(h["sentence"]) <= 90 else h["sentence"][:87] + "..."
        lines.append(f"  line {h['line']}: \"{h['phrase']}\" — {s}")
    if share > threshold:
        lines.append(f"Over threshold ({threshold:g}%): rewrite the listed clauses in active voice.")
    return "\n".join(lines)


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    text = ("The report was written by the team. It is reviewed every quarter. The server crashed. "
            "Changes are being deployed now. The quick brown fox jumps. The wall is red.\n"
            "Nothing happened.")
    r = scan(text)
    assert r["sentences"] == 7, r["sentences"]
    phrases = [h["phrase"].lower() for h in r["hits"]]
    assert phrases == ["was written", "is reviewed", "are being deployed"], phrases
    assert r["hits"][2]["line"] == 1 and r["hits"][2]["sentence"] == "Changes are being deployed now."
    assert scan("Active voice only here.")["hits"] == []
    print("passive_scan: self-test passed")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path", nargs="?")
    ap.add_argument("--threshold", type=float, default=30, help="passive share %% that triggers exit 1")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    text = open(a.path, encoding="utf-8").read() if a.path else sys.stdin.read()
    r = scan(text)
    print(render(r, a.threshold))
    return 1 if r["sentences"] and 100 * len(r["hits"]) / r["sentences"] > a.threshold else 0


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
