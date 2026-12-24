#!/usr/bin/env python3
"""Count dialogue paragraphs and how many rely on a speech verb tag.

Usage: python3 dialogue_tags.py scene.txt [--threshold 70] [--json] [--self-test]
"""
from __future__ import annotations

import argparse
import json
import re
import sys

TAG = re.compile(
    r"\b(said|says|asked|asks|replied|replies|answered|answers|whispered|shouted|muttered|"
    r"murmured|exclaimed|shouted|growled|snapped|added|continued|told|cried|breathed|hissed)\b",
    re.I,
)
QUOTE = re.compile(r'["“«]')


def analyse(text: str) -> dict:
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    dialogue = [p for p in paras if QUOTE.search(p)]
    tagged = [p for p in dialogue if TAG.search(p)]
    counts: dict[str, int] = {}
    for p in dialogue:
        for m in TAG.finditer(p):
            w = m.group(0).lower()
            counts[w] = counts.get(w, 0) + 1
    return {
        "paragraphs": len(paras),
        "dialogue_paragraphs": len(dialogue),
        "tagged_paragraphs": len(tagged),
        "tagged_pct": round(100 * len(tagged) / len(dialogue), 1) if dialogue else 0.0,
        "most_common": sorted(counts.items(), key=lambda kv: -kv[1])[:5],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("path", nargs="?")
    ap.add_argument("--threshold", type=float, default=70, help="tag %% above which to warn")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return _self_test()
    text = open(a.path, encoding="utf-8").read() if a.path else sys.stdin.read()
    r = analyse(text)
    if a.json:
        print(json.dumps(r, indent=2))
        return 0
    print(f"{r['dialogue_paragraphs']} dialogue paragraphs out of {r['paragraphs']}; "
          f"{r['tagged_paragraphs']} ({r['tagged_pct']}%) use a speech verb")
    if r["most_common"]:
        print("most common: " + ", ".join(f"{w} x{n}" for w, n in r["most_common"]))
    print("fine - most lines carry no tag" if r["tagged_pct"] <= a.threshold
          else f"WARN over {a.threshold:g}% of dialogue lines are tagged; consider action beats")
    return 0


def _self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    sample = (
        '"Where were you?" she asked.\n\n'
        'He set down the keys. "Out."\n\n'
        'The kettle screamed. "I called twice."\n\n'
        'It was not an apology, and she knew it.\n\n'
        '"Fine," she said. "Fine."\n'
    )
    r = analyse(sample)
    assert r["paragraphs"] == 5 and r["dialogue_paragraphs"] == 4, r
    assert r["tagged_paragraphs"] == 2 and r["tagged_pct"] == 50.0, r
    assert analyse("No dialogue here.\n\nNone at all.")["tagged_pct"] == 0.0
    print("dialogue tag self-test ok")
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
