#!/usr/bin/env python3
"""Flag CSS rules that give buttons or links a declared box under 44x44 px.

Static heuristic: reads width/height/min-width/min-height in px from rule
blocks whose selector mentions button, .btn, a, or [role=button].

Usage:
  python3 tap_target_audit.py styles.css [--min 44] [--json]
  python3 tap_target_audit.py --self-test
"""
from __future__ import annotations

import argparse
import json
import re

RULE_RE = re.compile(r"([^{}]+)\{([^{}]*)\}")
DECL_RE = re.compile(r"(min-width|min-height|width|height)\s*:\s*([0-9.]+)px")
TARGET_RE = re.compile(r"(^|[,\s>+~])(button|a|\.btn|\[role=[\"']?button)", re.I)


def parse(css: str, minimum: float) -> dict:
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    flagged, checked = [], 0
    for sel, body in RULE_RE.findall(css):
        sel_clean = " ".join(sel.split())
        if not TARGET_RE.search(sel_clean):
            continue
        decls = {k: float(v) for k, v in DECL_RE.findall(body)}
        if not decls:
            continue
        checked += 1
        problems = []
        for prop in ("width", "min-width"):
            if prop in decls and decls[prop] < minimum:
                problems.append(f"{prop} {decls[prop]:g}px < {minimum:g}px")
        for prop in ("height", "min-height"):
            if prop in decls and decls[prop] < minimum:
                problems.append(f"{prop} {decls[prop]:g}px < {minimum:g}px")
        if problems:
            flagged.append({"selector": sel_clean, "declarations": decls, "problems": problems})
    return {"checked_rules": checked, "flagged": flagged, "minimum_px": minimum}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("path", nargs="?")
    ap.add_argument("--min", type=float, default=44.0)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if a.self_test:
        css = """
        button { width: 100%; padding: 12px; }
        .btn { width: 32px; height: 32px; }
        a { min-height: 24px; }
        .headline { font-size: 2rem; }
        a.nav { padding: 4px; }
        """
        res = parse(css, 44)
        assert res["checked_rules"] == 2, res
        sels = [f["selector"] for f in res["flagged"]]
        assert sels == [".btn", "a"], res["flagged"]
        assert parse(".btn { height: 48px; }", 44)["flagged"] == []
        print("self-test ok")
        return 0

    if not a.path:
        ap.error("path is required")
    res = parse(open(a.path, encoding="utf-8").read(), a.min)
    if a.json:
        print(json.dumps(res, indent=2))
    else:
        print(f"Tap target audit: {a.path} (min {res['minimum_px']:g}px)")
        print(f"rules checked   {res['checked_rules']}")
        print(f"flagged         {len(res['flagged'])}")
        for f in res["flagged"]:
            print(f"  ! {f['selector']}")
            for p in f["problems"]:
                print(f"      {p}")
    return 1 if res["flagged"] else 0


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
