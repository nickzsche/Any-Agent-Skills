#!/usr/bin/env python3
"""Flag repeated sentence openers in prose (same first word, especially consecutive).

Usage: python3 opener_variety.py --text examples/sample.md [--threshold 3] [--json]
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter

SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z\"“])")
WORD = re.compile(r"[A-Za-z']+")


def sentences(text: str) -> list[str]:
    text = re.sub(r"^#+.*$", "", text, flags=re.M)  # drop heading lines
    text = re.sub(r"```.*?```", "", text, flags=re.S)  # drop code blocks
    paras = [p.strip() for p in text.split("\n\n") if p.strip()]
    out: list[str] = []
    for p in paras:
        out += [s for s in SENT_SPLIT.split(p) if s.strip()]
    return out


def opener(s: str) -> str:
    m = WORD.search(s)
    return m.group(0).lower() if m else ""


def analyse(text: str, threshold: int) -> dict:
    sents = sentences(text)
    openers = [opener(s) for s in sents]
    counts = Counter(o for o in openers if o)
    repeats = {w: c for w, c in counts.items() if c >= threshold}
    consecutive = []
    for i in range(1, len(openers)):
        if openers[i] and openers[i] == openers[i - 1]:
            consecutive.append({"index": i, "word": openers[i], "sentence": sents[i][:60]})
    return {
        "sentences": len(sents),
        "distinct_openers": len(counts),
        "repeated": dict(sorted(repeats.items(), key=lambda kv: -kv[1])),
        "consecutive": consecutive,
        "top_share": max(counts.values()) / len(sents) if sents else 0,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", required=True)
    ap.add_argument("--threshold", type=int, default=3, help="report openers used at least this many times")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    r = analyse(open(a.text, encoding="utf-8").read(), a.threshold)
    if a.json:
        print(json.dumps(r, indent=2, ensure_ascii=False))
        return 0
    print(f"{r['sentences']} sentences, {r['distinct_openers']} distinct openers")
    if r["repeated"]:
        print("overused openers: " + ", ".join(f"{w}×{c}" for w, c in r["repeated"].items()))
    else:
        print("no opener repeated " + f"{a.threshold}+ times")
    if r["consecutive"]:
        print("consecutive repeats:")
        for c in r["consecutive"]:
            print(f"  sentence {c['index'] + 1} starts with '{c['word']}': {c['sentence']}…")
    return 0


def _self_test() -> None:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    text = "The cat sat. The dog ran. The bird flew. A fish swam. The cat napped.\n\nThe dog barked."
    r = analyse(text, 3)
    assert r["sentences"] == 6, r
    assert r["repeated"] == {"the": 5}, r
    assert [c["index"] for c in r["consecutive"]] == [1, 2, 5], r  # 2,3 chain and 'The cat napped. The dog barked.' across the paragraph break
    assert abs(r["top_share"] - 5 / 6) < 1e-9
    code = "# Title\n\n```py\nx = 1. y = 2.\n```\n\nProse here. Prose again."
    assert analyse(code, 2)["sentences"] == 2
    assert analyse("One two.", 3)["repeated"] == {}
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
