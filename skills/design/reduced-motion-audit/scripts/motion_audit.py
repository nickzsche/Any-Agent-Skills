#!/usr/bin/env python3
"""Report animation/transition/scroll-behavior rules that lack a reduced-motion guard.

Usage:
  python3 motion_audit.py styles/
  python3 motion_audit.py a.css b.css --json
  python3 motion_audit.py --self-test
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

MOTION_PROP = re.compile(
    r"(?<![-\w])(animation(?:-name)?|transition(?:-property)?|scroll-behavior)\s*:\s*([^;{}]*)")
SAFE_VALUES = {"none", "initial", "inherit", "unset", "revert", "auto", "0", "0s", "0ms"}


def strip_comments(css: str) -> str:
    return re.sub(r"/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m.group(0)),
                  css, flags=re.S)


def scan_css(css: str) -> list[tuple[int, str]]:
    """Return [(line, declaration)] for unguarded motion declarations."""
    css = strip_comments(css)
    findings: list[tuple[int, str]] = []
    stack: list[bool] = []          # one entry per open block: is reduced-motion media
    buf: list[str] = []
    seg_line = 1
    started = False
    line = 1

    def in_reduced() -> bool:
        return any(stack)

    def flush(line_no: int) -> None:
        seg = "".join(buf).strip()
        if seg and not in_reduced():
            m = MOTION_PROP.search(seg)
            if m:
                value = m.group(2).strip()
                if value and value.split()[0].lower() not in SAFE_VALUES:
                    findings.append((line_no, " ".join(seg.split())))
        buf.clear()

    for ch in css:
        if ch == "{":
            prelude = "".join(buf).strip()
            is_reduced = bool(re.search(r"prefers-reduced-motion", prelude))
            stack.append(is_reduced)
            buf.clear()
            started = False
        elif ch == "}":
            flush(seg_line)
            if stack:
                stack.pop()
            started = False
        elif ch == ";":
            flush(seg_line)
            started = False
        else:
            if ch == "\n":
                line += 1
            if not ch.isspace() and not started:
                seg_line = line
                started = True
            buf.append(ch)
    flush(seg_line)
    return findings


def scan_file(path: Path) -> list[tuple[int, str]]:
    return scan_css(path.read_text(encoding="utf-8", errors="replace"))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("paths", nargs="*", type=Path)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if args.self_test:
        css = """
/* animation: commented-out 1s; */
.card { transition: transform .2s ease; }
.ok { animation: none; }
@media (prefers-reduced-motion: reduce) {
  .card { transition: none; }
  .spinner { animation: none; }
}
.hero { scroll-behavior: smooth; }
@keyframes spin { from { transform: rotate(0) } to { transform: rotate(360deg) } }
"""
        got = scan_css(css)
        props = [decl.split(":")[0].strip() for _, decl in got]
        assert props == ["transition", "scroll-behavior"], got
        assert got[0][0] == 3 and got[1][0] == 9, got
        assert scan_css("@media (prefers-reduced-motion: reduce) { a { animation: x 1s } }") == []
        print("self-test ok")
        return 0

    files: list[Path] = []
    for p in args.paths:
        if p.is_dir():
            files += sorted(list(p.rglob("*.css")) + list(p.rglob("*.scss")))
        else:
            files.append(p)
    if not files:
        print("error: no CSS files given", file=sys.stderr)
        return 2

    result = {}
    total = 0
    for f in files:
        if not f.is_file():
            print(f"error: not a file: {f}", file=sys.stderr)
            return 2
        hits = scan_file(f)
        if hits:
            result[str(f)] = [{"line": ln, "declaration": d} for ln, d in hits]
            total += len(hits)

    if args.json:
        print(json.dumps({"findings": total, "files": result}, indent=2))
    else:
        for f, hits in result.items():
            for h in hits:
                print(f"{f}:{h['line']}  {h['declaration']}")
        print(f"{total} motion rule(s) without a prefers-reduced-motion fallback "
              f"in {len(result)} of {len(files)} file(s)")
    return 1 if total else 0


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
