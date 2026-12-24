#!/usr/bin/env python3
"""Find CSS focus rules that remove the focus indicator without a replacement.

Usage:
  python3 focus_audit.py styles.css [more.css ...]
  python3 focus_audit.py src/ --ext .css,.scss
  python3 focus_audit.py --self-test
Exit 1 when a :focus rule removes the outline with no replacement.
"""
from __future__ import annotations

import argparse
import re
import sys
import tempfile
from pathlib import Path

REMOVE_RE = re.compile(r"outline\s*:\s*(?:none|0)\b|outline-style\s*:\s*none|outline-width\s*:\s*0\b")
REPLACE_RE = re.compile(r"box-shadow\s*:|border(?:-[a-z]+)?\s*:|background(?:-color)?\s*:|text-decoration\s*:")


def css_blocks(text: str) -> list[tuple[str, str, int]]:
    text = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"), text, flags=re.S)
    stack: list[int] = []
    blocks: list[tuple[str, str, int]] = []
    for m in re.finditer(r"[{}]", text):
        if m.group() == "{":
            stack.append(m.start())
        elif stack:
            start = stack.pop()
            prev = max(
                text.rfind("}", 0, start),
                text.rfind(";", 0, start),
                text.rfind("{", 0, start),
                -1,
            )
            sel = text[prev + 1:start].strip()
            body = text[start + 1:m.start()]
            if "{" not in body:
                blocks.append((sel or "(root)", body, text.count("\n", 0, start) + 1))
    return blocks


def audit_css(text: str) -> list[tuple[int, str, str]]:
    issues: list[tuple[int, str, str]] = []
    for sel, body, line in css_blocks(text):
        if not REMOVE_RE.search(body):
            continue
        low = sel.lower()
        if ":focus" in low:
            if "not(:focus-visible)" in low:
                continue
            if not REPLACE_RE.search(body):
                issues.append((line, "error", f"removes outline with no replacement: {sel}"))
        else:
            issues.append((line, "warn", f"outline removed outside a :focus rule: {sel}"))
    return issues


def selftest() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    css = """
    /* comment */
    .a:focus { outline: none; }
    .b:focus { outline: 0; box-shadow: 0 0 0 2px #06c; }
    .c:focus-visible { outline: none; border: 2px solid currentColor; }
    .d:focus:not(:focus-visible) { outline: none; }
    .e { outline: none; }
    @media (prefers-contrast: more) { .f:focus { outline-style: none; } }
    """
    issues = audit_css(css)
    errs = [(l, msg) for l, kind, msg in issues if kind == "error"]
    warns = [(l, msg) for l, kind, msg in issues if kind == "warn"]
    assert len(errs) == 2, issues  # .a and .f
    assert len(warns) == 1, issues    # .e
    assert any(".a:focus" in m for _, m in errs)
    assert any(".e" in m for _, m in warns)
    assert not any(".b:focus" in m or ".c:focus-visible" in m or ".d:focus" in m for _, _, m in issues)
    assert audit_css(".x:focus { outline: none; background: #fff; }") == []
    print("self-test ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--ext", default=".css,.scss,.sass")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return selftest()
    if not a.paths:
        ap.error("path required")
    exts = {e.strip().lower() for e in a.ext.split(",")}
    files: list[Path] = []
    for raw in a.paths:
        p = Path(raw)
        if p.is_dir():
            files += sorted(f for f in p.rglob("*") if f.suffix.lower() in exts)
        else:
            files.append(p)
    errors = 0
    warns = 0
    for f in files:
        for line, kind, msg in audit_css(f.read_text(encoding="utf-8", errors="ignore")):
            print(f"{f}:{line}: [{kind}] {msg}")
            errors += kind == "error"
            warns += kind == "warn"
    print(f"\n{len(files)} files, {errors} errors, {warns} warnings")
    return 1 if errors else 0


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
