#!/usr/bin/env python3
"""Audit CSS spacing values (margin/padding/gap) against a 4px grid.

Usage:
  python3 css_spacing_audit.py styles/ [--grid 4] [--base 16] [--json]
  python3 css_spacing_audit.py --self-test

Only px and rem values are checked; percentages, vh/vw, calc(), var() and em are
skipped. Exit 0 clean, 1 when off-grid values exist, 2 on unreadable paths.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

SPACING_PROPS = ("margin", "padding", "gap", "row-gap", "column-gap",
                 "margin-top", "margin-right", "margin-bottom", "margin-left",
                 "padding-top", "padding-right", "padding-bottom", "padding-left")
DECL_RE = re.compile(r"\b(" + "|".join(p.replace("-", r"\-") for p in SPACING_PROPS) + r")\s*:\s*([^;}{]+)")
VAL_RE = re.compile(r"([+-]?\d*\.?\d+)(px|rem)\b")


def scan_css(text: str, grid: float = 4.0, base: float = 16.0) -> list[dict]:
    hits = []
    for m in DECL_RE.finditer(text):
        line = text.count("\n", 0, m.start()) + 1
        prop, value = m.group(1), m.group(2).strip()
        if "var(" in value or "calc(" in value:
            continue
        for vm in VAL_RE.finditer(value):
            num = float(vm.group(1))
            unit = vm.group(2)
            px = num * base if unit == "rem" else num
            if px == 0:
                continue
            if abs(px / grid - round(px / grid)) > 1e-6:
                hits.append({"line": line, "property": prop, "value": vm.group(0),
                             "px": px, "raw": value})
    return hits


def scan_paths(paths: list[str], grid: float, base: float) -> dict:
    files = 0
    hits = []
    for raw in paths:
        p = Path(raw)
        if p.is_dir():
            targets = sorted(x for x in p.rglob("*.css") if x.is_file())
        elif p.exists():
            targets = [p]
        else:
            raise FileNotFoundError(raw)
        for f in targets:
            files += 1
            text = f.read_text(encoding="utf-8", errors="replace")
            for h in scan_css(text, grid, base):
                h["file"] = str(f)
                hits.append(h)
    by_value: dict[str, int] = defaultdict(int)
    for h in hits:
        by_value[h["value"]] += 1
    return {"files": files, "hits": hits, "by_value": dict(by_value)}


def render(res: dict, grid: float) -> str:
    if not res["files"]:
        return "no CSS files found"
    if not res["hits"]:
        return f"Clean: {res['files']} CSS file(s), all spacing values on the {grid:g}px grid"
    lines = []
    for h in res["hits"]:
        lines.append(f"{h['file']}:{h['line']} {h['property']}: {h['value']} (= {h['px']:g}px, off {grid:g}px grid)")
    summary = ", ".join(f"{v} x{n}" for v, n in sorted(res["by_value"].items()))
    lines.append(f"{len(res['hits'])} off-grid value(s) in {res['files']} file(s): {summary}")
    return "\n".join(lines)


SAMPLE_CSS = """\
.card {
  padding: 16px;
  margin: 12px 0;
  gap: 8px;
}
.card--tight {
  padding: 10px 15px;
  margin: 0.5rem;
  gap: 1.1rem;
  width: calc(100% - 13px);
}
"""


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    hits = scan_css(SAMPLE_CSS)
    values = {(h["line"], h["property"], h["value"]) for h in hits}
    # 16, 12, 8 are on grid; 10 and 15 off; 0.5rem = 8 ok; 1.1rem = 17.6 off
    assert (7, "padding", "10px") in values
    assert (7, "padding", "15px") in values
    assert (9, "gap", "1.1rem") in values
    assert all(v[2] not in ("16px", "8px", "0.5rem", "0") for v in values)
    assert not any(v[1] == "width" for v in values)
    assert len(hits) == 3
    # calc()/var() declarations are skipped entirely
    assert scan_css(".a { margin: calc(100% - 7px); padding: var(--s); }") == []
    # base scaling: 1rem = 16px on a 4px grid; with base 10 it is 10px -> off
    assert scan_css(".a { padding: 1rem; }", grid=4, base=16) == []
    assert len(scan_css(".a { padding: 1rem; }", grid=4, base=10)) == 1
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        (d / "a.css").write_text(SAMPLE_CSS, encoding="utf-8")
        (d / "sub").mkdir()
        (d / "sub" / "b.css").write_text(".b { margin: 3px; }\n", encoding="utf-8")
        (d / "notes.txt").write_text("ignore", encoding="utf-8")
        res = scan_paths([str(d)], 4, 16)
        assert res["files"] == 2 and len(res["hits"]) == 4
        assert res["by_value"]["3px"] == 1
        out = render(res, 4)
        assert "4 off-grid value(s) in 2 file(s)" in out
        assert json.loads(json.dumps(res))["files"] == 2
        try:
            scan_paths([str(d / "missing")], 4, 16)
            raise AssertionError("missing path should raise")
        except FileNotFoundError:
            pass
    assert render({"files": 1, "hits": [], "by_value": {}}, 4).startswith("Clean:")
    assert render({"files": 0, "hits": [], "by_value": {}}, 4) == "no CSS files found"
    print("self-test ok")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--grid", type=float, default=4.0)
    ap.add_argument("--base", type=float, default=16.0, help="px per rem")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        self_test()
        return 0
    if not args.paths:
        ap.error("one or more CSS files/directories required (or --self-test)")
    if args.grid <= 0 or args.base <= 0:
        ap.error("--grid and --base must be positive")
    try:
        res = scan_paths(args.paths, args.grid, args.base)
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(res, indent=2) if args.json else render(res, args.grid))
    return 1 if res["hits"] else 0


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
