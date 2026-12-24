#!/usr/bin/env python3
"""Find which CSS selectors in a stylesheet match nothing in a given HTML page.

Usage:
  python3 css_unused.py style.css page.html [--json]
  python3 css_unused.py --self-test

A selector is "unused" when querySelector(selector) returns null on the page.
Only simple selectors are tested (no pseudo-classes/states, no @-rules).
"""
from __future__ import annotations

import argparse
import json
import re
import sys

RULE = re.compile(r"([^{}]+)\{[^{}]*\}")
SKIP_PARTS = (":hover", ":focus", ":active", ":visited", "::", "@", ":", "[")
# ponytail: ':' in SKIP_PARTS means every pseudo-class is skipped, including
# :root / :not() — upgrade to a real parser (cssutils/tinycss2) if needed


def selectors(css: str) -> list[str]:
    out = []
    for m in RULE.finditer(_strip_comments(css)):
        for s in m.group(1).split(","):
            s = " ".join(s.split())
            if s and not any(p in s for p in SKIP_PARTS):
                out.append(s)
    return out


def _strip_comments(css: str) -> str:
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    css = re.sub(r"@[\w-]+[^{]*\{(?:[^{}]*\{[^{}]*\})*[^{}]*\}", "", css)  # drop @media/@supports blocks
    return re.sub(r"@[^;{]+;", "", css)  # drop @import / @charset


def unused(css: str, html: str) -> dict:
    from html.parser import HTMLParser

    class Tags(HTMLParser):
        def __init__(self):
            super().__init__()
            self.tags, self.classes, self.ids = [], [], []

        def handle_starttag(self, tag, attrs):
            self.tags.append(tag)
            a = dict(attrs)
            if a.get("class"):
                self.classes += a["class"].split()
            if a.get("id"):
                self.ids.append(a["id"])

    p = Tags()
    p.feed(html)
    used, dead = [], []
    for s in selectors(css):
        if _matches(s, p):
            used.append(s)
        else:
            dead.append(s)
    return {"used": used, "unused": dead, "total": len(used) + len(dead)}


def _matches(sel: str, p) -> bool:
    # compound selectors: last simple part decides; ancestors not checked (ponytail)
    last = sel.split()[-1]
    m = re.match(r"^([a-zA-Z][\w-]*)?((?:[.#][\w-]+)*)$", last)
    if not m:
        return False
    tag, rest = m.group(1), m.group(2)
    if tag and tag.lower() not in p.tags:
        return False
    for part in re.findall(r"[.#][\w-]+", rest or ""):
        kind, name = part[0], part[1:]
        if kind == "." and name not in p.classes:
            return False
        if kind == "#" and name not in p.ids:
            return False
    return True


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("css", nargs="?")
    ap.add_argument("html", nargs="?")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if args.self_test:
        css = "body{margin:0} .card{} #main{} .gone{} a:hover{} @media (min-width:1px){.m{}}"
        html = '<body><div id="main" class="card"></div></body>'
        r = unused(css, html)
        assert r["unused"] == [".gone"], r
        assert set(r["used"]) == {"body", ".card", "#main"}, r
        print("self-test ok")
        return 0

    if not (args.css and args.html):
        ap.error("css and html paths required")
    try:
        r = unused(open(args.css).read(), open(args.html).read())
    except Exception as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(r, indent=2))
        return 0
    print(f"{len(r['unused'])} of {r['total']} selectors unused on this page:")
    for s in r["unused"]:
        print(f"  {s}")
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
