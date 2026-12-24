#!/usr/bin/env python3
"""Audit source files for a license or SPDX header.

Usage:
  python3 license_header_audit.py --root . [--ext .py,.js] [--json]
  python3 license_header_audit.py --self-test
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from collections import Counter
from pathlib import Path

SPDX = re.compile(r"SPDX-License-Identifier:\s*([\w.+-]+)")
COPYRIGHT = re.compile(r"copyright|\(c\)", re.I)
DEFAULT_EXT = {".py": 5, ".js": 5, ".ts": 5, ".go": 5, ".java": 5, ".rb": 5, ".rs": 5, ".cpp": 5, ".c": 5, ".h": 5}
SKIP = {".git", "node_modules", "vendor", "__pycache__", "dist", "build"}


def head(path: Path, lines: int) -> str:
    try:
        return "".join(path.open(encoding="utf-8", errors="ignore").readlines()[:lines])
    except OSError:
        return ""


def audit(root: Path, exts: set[str], header_lines: int) -> dict:
    files = []
    missing, spdx_counts = [], Counter()
    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.suffix not in exts:
            continue
        if any(part in SKIP for part in p.parts):
            continue
        files.append(p)
        text = head(p, header_lines)
        m = SPDX.search(text)
        if m:
            spdx_counts[m.group(1)] += 1
        elif not COPYRIGHT.search(text):
            missing.append(str(p.relative_to(root)))
    return {
        "root": str(root),
        "files_scanned": len(files),
        "with_spdx": sum(spdx_counts.values()),
        "missing_header": missing,
        "spdx_ids": dict(spdx_counts),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--ext", default="")
    ap.add_argument("--header-lines", type=int, default=5)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if a.self_test:
        with tempfile.TemporaryDirectory() as td:
            r = Path(td)
            (r / "a.py").write_text("# SPDX-License-Identifier: MIT\nprint(1)\n")
            (r / "b.py").write_text("# Copyright 2026 Acme\nprint(2)\n")
            (r / "c.py").write_text("print(3)\n")
            (r / "d.md").write_text("no header\n")
            (r / "sub").mkdir()
            (r / "sub" / "e.py").write_text("# SPDX-License-Identifier: Apache-2.0\n")
            res = audit(r, {".py"}, 5)
            assert res["files_scanned"] == 4, res
            assert res["missing_header"] == ["c.py"], res
            assert res["spdx_ids"] == {"MIT": 1, "Apache-2.0": 1}, res
        print("self-test ok")
        return 0

    exts = {e if e.startswith(".") else "." + e for e in a.ext.split(",")} if a.ext else set(DEFAULT_EXT)
    res = audit(Path(a.root), exts, a.header_lines)
    if a.json:
        print(json.dumps(res, indent=2))
    else:
        print(f"License header audit: {res['root']}")
        print(f"files scanned   {res['files_scanned']}")
        print(f"with SPDX       {res['with_spdx']}")
        print(f"missing header  {len(res['missing_header'])}")
        for f in res["missing_header"][:30]:
            print(f"  - {f}")
        if len(res["missing_header"]) > 30:
            print(f"  ... {len(res['missing_header']) - 30} more")
        for k, v in sorted(res["spdx_ids"].items()):
            print(f"  {k}: {v}")
    return 1 if res["missing_header"] else 0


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
