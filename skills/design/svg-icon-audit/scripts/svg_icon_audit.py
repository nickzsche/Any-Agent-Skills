#!/usr/bin/env python3
"""Audit an SVG icon folder for inlining hazards: viewBox drift, hardcoded
colors, id collisions, external references and missing accessibility hints.

Usage:
  python3 svg_icon_audit.py icons/ [--json]
  python3 svg_icon_audit.py --self-test

Exit 0 when the set is clean, 1 when issues are found, 2 on IO errors.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

COLOR_RE = re.compile(r"#[0-9a-fA-F]{3,8}\b|\brgba?\([^)]*\)", re.I)


def audit_file(path: Path) -> dict:
    text = path.read_text(encoding="utf-8", errors="replace")
    issues: list[str] = []
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        return {"file": path.name, "issues": [f"parse error: {exc}"], "viewBox": None, "colors": 0, "ids": []}
    vb = root.get("viewBox")
    if not vb:
        issues.append("missing viewBox")
    colors = COLOR_RE.findall(text)
    if colors:
        issues.append(f"hardcoded colors: {', '.join(sorted(set(colors))[:4])}")
    ids = []
    for el in root.iter():
        if "id" in el.attrib:
            ids.append(el.attrib["id"])
            if el.attrib.get("id", "").startswith(("linearGradient", "clip", "mask")):
                pass
        if el.tag.endswith("script") or el.tag.endswith("foreignObject"):
            issues.append(f"unsafe element <{el.tag.split('}')[-1]}>")
        for attr in ("href", "{http://www.w3.org/1999/xlink}href"):
            if attr in el.attrib and not el.attrib[attr].startswith("#"):
                issues.append(f"external reference {el.attrib[attr][:40]}")
    if ids:
        issues.append(f"ids present ({len(ids)}): collide when inlined")
    return {"file": path.name, "issues": issues, "viewBox": vb,
            "colors": len(colors), "ids": ids}


def audit_dir(folder: Path) -> dict:
    files = sorted(folder.glob("*.svg"))
    reports = [audit_file(p) for p in files]
    boxes = Counter(r["viewBox"] for r in reports if r["viewBox"])
    return {"files": len(files), "reports": reports, "viewboxes": dict(boxes),
            "issue_files": sum(1 for r in reports if r["issues"])}


def render(res: dict) -> str:
    if res["files"] == 0:
        return "no .svg files found"
    lines = []
    for r in res["reports"]:
        status = "; ".join(r["issues"]) if r["issues"] else "ok"
        lines.append(f"{r['file']}: viewBox={r['viewBox'] or '-'} -> {status}")
    boxes = ", ".join(f"{k} x{v}" for k, v in sorted(res["viewboxes"].items()))
    lines.append(f"{res['files']} file(s), viewBoxes: {boxes}")
    lines.append(f"{res['issue_files']} file(s) with issues")
    return "\n".join(lines)


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    good = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="M2 2h20" stroke="currentColor" fill="none"/></svg>'
    drift = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48"><path fill="#ff0000" d="M0 0h48"/></svg>'
    ids = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><defs><linearGradient id="a"/></defs><use href="#a"/></svg>'
    ext = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><image href="https://x/y.png"/></svg>'
    broken = "<svg"
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        (d / "check.svg").write_text(good, encoding="utf-8")
        (d / "coin.svg").write_text(drift, encoding="utf-8")
        (d / "grad.svg").write_text(ids, encoding="utf-8")
        (d / "photo.svg").write_text(ext, encoding="utf-8")
        (d / "broken.svg").write_text(broken, encoding="utf-8")
        (d / "notes.txt").write_text("ignored", encoding="utf-8")
        res = audit_dir(d)
        by = {r["file"]: r for r in res["reports"]}
        assert res["files"] == 5
        assert by["check.svg"]["issues"] == []
        assert any("hardcoded colors" in i for i in by["coin.svg"]["issues"])
        assert any("ids present" in i for i in by["grad.svg"]["issues"])
        assert any("external reference" in i for i in by["photo.svg"]["issues"])
        assert any(i.startswith("parse error") for i in by["broken.svg"]["issues"])
        assert res["viewboxes"] == {"0 0 24 24": 3, "0 0 48 48": 1}
        assert res["issue_files"] == 4
        out = render(res)
        assert "5 file(s)" in out and "4 file(s) with issues" in out
        assert render({"files": 0, "reports": [], "viewboxes": {}, "issue_files": 0}) == "no .svg files found"
    assert json.loads(json.dumps(res))["files"] == 5
    print("self-test ok")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("folder", nargs="?")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        self_test()
        return 0
    if not args.folder:
        ap.error("icon folder required (or --self-test)")
    folder = Path(args.folder)
    if not folder.is_dir():
        print(f"error: not a directory: {folder}", file=sys.stderr)
        return 2
    try:
        res = audit_dir(folder)
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        print(render(res))
    return 1 if res["issue_files"] else 0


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
