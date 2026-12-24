#!/usr/bin/env python3
"""Flag filler words, hedges and cliche phrases in prose with line numbers.

Usage:
  python3 weasel_word_scan.py draft.md [--json] [--all]
  python3 weasel_word_scan.py --self-test

Skips fenced code blocks and inline URLs. Exit 0 when clean, 1 when hits exist, 2 on IO error.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict

HEDGES = ["very", "really", "quite", "rather", "somewhat", "actually", "basically",
          "literally", "honestly", "simply", "just", "truly", "arguably", "fairly"]
PHRASES = {
    "in order to": "to",
    "due to the fact that": "because",
    "at this point in time": "now",
    "in the event that": "if",
    "has the ability to": "can",
    "a large number of": "many",
    "it is important to note that": "note that",
    "in today's world": "(cut)",
    "at the end of the day": "(cut)",
    "think outside the box": "(cut)",
    "game-changer": "(cut)",
    "best-in-class": "(cut)",
    "cutting-edge": "(cut)",
    "low-hanging fruit": "(cut)",
    "take it to the next level": "(cut)",
    "circle back": "(cut)",
    "going forward": "(cut)",
    "deep dive": "analysis",
    "seamless": "(cut)",
    "robust": "(cut)",
    "leverage": "use",
}
FENCE_RE = re.compile(r"^\s*(```|~~~)")
URL_RE = re.compile(r"https?://\S+|\[[^\]]*\]\([^)]*\)")
WORD_RE = re.compile(r"[A-Za-z][A-Za-z'-]*")
HEDGE_RE = {w: re.compile(rf"\b{w}\b", re.I) for w in HEDGES}
PHRASE_RE = {p: re.compile(rf"\b{re.escape(p)}\b", re.I) for p in PHRASES}


def scan_text(text: str) -> dict:
    lines = text.splitlines()
    hits: list[dict] = []
    words = 0
    in_code = False
    for lineno, line in enumerate(lines, 1):
        if FENCE_RE.match(line):
            in_code = not in_code
            continue
        if in_code:
            continue
        clean = URL_RE.sub(" ", line)
        words += len(WORD_RE.findall(clean))
        line_hits = []
        for word, rx in HEDGE_RE.items():
            n = len(rx.findall(clean))
            if n:
                line_hits.append({"kind": "hedge", "term": word, "count": n, "suggestion": "(cut)"})
        for phrase, rx in PHRASE_RE.items():
            n = len(rx.findall(clean))
            if n:
                line_hits.append({"kind": "phrase", "term": phrase, "count": n,
                                  "suggestion": PHRASES[phrase]})
        for h in line_hits:
            hits.append({"line": lineno, **h})
    total_terms = sum(h["count"] for h in hits)
    density = (total_terms / words * 100) if words else 0.0
    return {"lines": len(lines), "words": words, "hits": hits,
            "total": total_terms, "density": density}


def render(res: dict, show_all: bool = False) -> str:
    if not res["hits"]:
        return f"Clean: no filler or hedge terms in {res['words']} words ({res['lines']} lines)"
    by_line: dict[int, list[dict]] = defaultdict(list)
    for h in res["hits"]:
        by_line[h["line"]].append(h)
    lines = []
    for lineno in sorted(by_line):
        parts = []
        for h in by_line[lineno]:
            label = f"{h['term']} x{h['count']}" if h["count"] > 1 else h["term"]
            parts.append(f"{label} -> {h['suggestion']}")
        lines.append(f"line {lineno}: " + "; ".join(parts))
    if not show_all and len(lines) > 20:
        lines = lines[:20] + [f"... {len(by_line) - 20} more lines (use --all)"]
    lines.append(f"{res['total']} hit(s) in {res['words']} words ({res['density']:.1f}%)")
    return "\n".join(lines)


SAMPLE = """\
# Draft

It is important to note that this is very simple and really just works.

In order to ship, we basically need a deep dive on the game-changer.

```python
# very really just in order to inside code
print("not scanned")
```

See [the docs](https://example.com/very/just) or https://example.com/robust.
"""


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    res = scan_text(SAMPLE)
    terms = {(h["line"], h["term"]): h["count"] for h in res["hits"]}
    assert ("it is important to note that" in [h["term"] for h in res["hits"]])
    assert terms[(3, "very")] == 1 and terms[(3, "really")] == 1 and terms[(3, "just")] == 1
    assert terms[(5, "in order to")] == 1 and terms[(5, "basically")] == 1
    assert terms[(5, "deep dive")] == 1 and terms[(5, "game-changer")] == 1
    # code fence and URLs are not scanned
    assert not any(h["line"] in (8, 9) for h in res["hits"])
    assert not any(h["term"] in ("seamless", "robust") for h in res["hits"])
    assert res["words"] > 10 and res["total"] == sum(terms.values())
    assert abs(res["density"] - res["total"] / res["words"] * 100) < 1e-9
    clean = scan_text("The build takes four seconds.\n")
    assert clean["hits"] == [] and clean["total"] == 0
    assert render(clean).startswith("Clean:")
    out = render(res)
    assert "line 3:" in out and "1 hit(s)" not in out or "hit(s)" in out
    assert "hit(s) in" in out
    # JSON round-trip
    assert json.loads(json.dumps(res))["total"] == res["total"]
    # Suggestion mapping
    assert any(h["term"] == "leverage" for h in scan_text("We leverage the cache.")["hits"] if h["suggestion"] == "use")
    print("self-test ok")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("path", nargs="?")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--all", action="store_true", help="print every line, not just the first 20")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        self_test()
        return 0
    if not args.path:
        ap.error("text path required (or --self-test)")
    try:
        with open(args.path, encoding="utf-8", errors="replace") as fh:
            text = fh.read()
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    res = scan_text(text)
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        print(render(res, args.all))
    return 1 if res["total"] else 0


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
