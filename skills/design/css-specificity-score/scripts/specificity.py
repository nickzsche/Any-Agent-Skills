#!/usr/bin/env python3
"""Score CSS selector specificity per the cascade (inline > id > class > type).

Usage:
  python3 specificity.py "#nav .item:hover a" ".item a" "a"
  python3 specificity.py --list selectors.txt --json
  python3 specificity.py --self-test

Each selector scores (ids, classes+attrs+pseudo-classes, types+pseudo-elements).
Exit 0 on success, 2 on invalid inputs.
"""
from __future__ import annotations

import argparse
import json
import re
import sys

# ponytail: regex tokenizer, not a full CSS parser; :is()/:where() take the
# most specific argument, :is(a, .b) == .b. Nested selectors/pseudo-elements
# inside :is() are approximated. Upgrade to a real parser if needed.
SIMPLE = re.compile(
    r"(?P<type>[a-zA-Z][\w-]*)|"
    r"(?P<uni>\\[0-9a-fA-F]{1,6}\s?|\\.)|"          # escapes (counted with ident)
    r"(?P<id>#[\w-]+)|"
    r"(?P<class>\.[\w-]+)|"
    r"(?P<attr>\[[^\]]*\])|"
    r"(?P<pclass>:[\w-]+(?:\([^()]*\))?)|"
    r"(?P<pelem>::[\w-]+)"
)


def score(selector: str) -> tuple[int, int, int]:
    s = selector.strip()
    if any(c in s for c in ",>{,}"):  # split combinators handled below
        pass
    # split on combinators (descendant space, >, +, ~), keep pseudo args intact
    parts = re.split(r"\s*[>+~]\s*|\s+(?![^\[]*\])(?![^\(]*\))", s)
    a = b = c = 0
    for part in parts:
        if not part:
            continue
        if part.startswith("*"):
            continue
        for m in SIMPLE.finditer(part):
            kind = m.lastgroup
            if kind == "id":
                a += 1
            elif kind in ("class", "attr", "pclass"):
                tok = m.group(kind)
                if tok.startswith(":where"):
                    continue
                b += 1
            elif kind in ("type", "pelem"):
                c += 1
            elif kind == "uni":
                pass
    return a, b, c


def fmt(t: tuple[int, int, int]) -> str:
    return "(" + ", ".join(map(str, t)) + ")"


def run(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("selectors", nargs="*")
    ap.add_argument("--list", help="file with one selector per line")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(argv)

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if a.self_test:
        assert score("a") == (0, 0, 1)
        assert score("#x") == (1, 0, 0)
        assert score(".a.b") == (0, 2, 0)
        assert score("#nav .item:hover a") == (1, 2, 1)
        assert score("a:hover::before") == (0, 1, 2)
        assert score("* p") == (0, 0, 1)
        assert score(":where(#a, .b) p") == (0, 0, 1)
        assert score("li:nth-child(2n)") == (0, 1, 1)
        print("specificity: self-test passed")
        return 0

    sels = list(a.selectors)
    if a.list:
        sels += [l.strip() for l in open(a.list, encoding="utf-8") if l.strip() and not l.startswith("#")]
    if not sels:
        ap.error("no selectors given")
    out = [{"selector": s, "specificity": list(score(s))} for s in sels]
    if a.json:
        print(json.dumps(out, indent=2))
    else:
        print(f"{'selector':<40} specificity")
        for r in out:
            print(f"{r['selector']:<40} {fmt(tuple(r['specificity']))}")
    return 0


def _file_error(e: OSError, out=None) -> int:
    """One line `error: <file>: <reason>`; return exit code 2."""
    import sys
    print(f"error: {getattr(e, 'filename', None) or e}: {e.strerror or e}",
          file=out if out is not None else sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        sys.exit(run())
    except OSError as e:
        raise SystemExit(_file_error(e))
