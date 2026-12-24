#!/usr/bin/env python3
"""Audit image alt text in markdown and HTML files for accessibility issues.

Usage:
  python3 alt_text_audit.py docs/
  python3 alt_text_audit.py page.md index.html --json
  python3 alt_text_audit.py --self-test
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

MD_IMG = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
HTML_IMG = re.compile(r"<img\b([^>]*)>", re.IGNORECASE)
ATTR_ALT = re.compile(r"\balt\s*=\s*(\"([^\"]*)\"|'([^']*)'|([^\s>]+))", re.IGNORECASE)
ATTR_SRC = re.compile(r"\bsrc\s*=\s*(\"([^\"]*)\"|'([^']*)'|([^\s>]+))", re.IGNORECASE)
REDUNDANT = re.compile(r"^(image|picture|photo|screenshot|graphic|pic)\s+of\b", re.I)
FILENAMEISH = re.compile(r"\.(png|jpe?g|gif|webp|svg|avif)$", re.I)
EXTENSIONS = {".md", ".markdown", ".html", ".htm"}


def classify(alt: str | None, src: str) -> tuple[str, str] | None:
    """Return (kind, message) or None when alt is fine, ('decorative', '') for empty."""
    if alt is None:
        return ("missing-alt", "missing alt attribute")
    text = alt.strip()
    if not text:
        return ("decorative", "")
    stem = Path(src.split("?")[0]).stem.lower()
    if FILENAMEISH.search(text) or text.lower() == stem:
        return ("filename-alt", f'alt looks like a filename: "{text}"')
    if REDUNDANT.match(text):
        return ("redundant-prefix", f'alt starts with a redundant prefix: "{text}"')
    if len(text) > 125:
        return ("too-long", f"alt is {len(text)} characters (limit 125)")
    return None


def scan_file(path: Path) -> tuple[list[dict], int, int]:
    text = path.read_text(encoding="utf-8", errors="replace")
    findings, images, decorative = [], 0, 0
    for lineno, line in enumerate(text.splitlines(), 1):
        for m in MD_IMG.finditer(line):
            alt, src = m.group(1), m.group(2)
            images += 1
            res = classify(alt, src)
            if res is None:
                continue
            kind, msg = res
            if kind == "decorative":
                decorative += 1
                continue
            findings.append({"file": str(path), "line": lineno, "kind": kind,
                             "message": msg, "src": src})
        for m in HTML_IMG.finditer(line):
            attrs = m.group(1)
            src_m = ATTR_SRC.search(attrs)
            src = src_m.group(2) or src_m.group(3) or src_m.group(4) if src_m else "?"
            alt_m = ATTR_ALT.search(attrs)
            alt = None
            if alt_m:
                alt = alt_m.group(2) if alt_m.group(2) is not None else (
                    alt_m.group(3) if alt_m.group(3) is not None else alt_m.group(4))
            images += 1
            res = classify(alt, src)
            if res is None:
                continue
            kind, msg = res
            if kind == "decorative":
                decorative += 1
                continue
            findings.append({"file": str(path), "line": lineno, "kind": kind,
                             "message": msg, "src": src})
    return findings, images, decorative


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("paths", nargs="*", type=Path)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if args.self_test:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            md = d / "page.md"
            md.write_text("\n".join([
                "![A bar chart of monthly sales](chart.png)",
                "![](spacer.png)",
                "![IMG_2043.JPG](IMG_2043.JPG)",
                "![Image of the dashboard](dash.png)",
                "![" + "very long alt " * 12 + "](wide.png)",
            ]), encoding="utf-8")
            html = d / "page.html"
            html.write_text("\n".join([
                '<img src="report.png">',
                '<img src="logo.svg" alt="Company logo">',
                '<img src="line.gif" alt="">',
            ]), encoding="utf-8")
            f_md, n_md, dec_md = scan_file(md)
            f_html, n_html, dec_html = scan_file(html)
            assert n_md == 5, n_md
            assert [f["kind"] for f in f_md] == ["filename-alt", "redundant-prefix",
                                                 "too-long"], f_md
            assert dec_md == 1 and dec_html == 1
            assert n_html == 3
            assert [f["kind"] for f in f_html] == ["missing-alt"], f_html
            assert "line" in f_html[0] and f_html[0]["line"] == 1
        print("self-test ok")
        return 0

    files: list[Path] = []
    for p in args.paths:
        if p.is_dir():
            files += sorted(f for f in p.rglob("*") if f.suffix.lower() in EXTENSIONS)
        elif p.is_file():
            files.append(p)
        else:
            print(f"error: not found: {p}", file=sys.stderr)
            return 2
    if not files:
        print("error: no markdown or HTML files given", file=sys.stderr)
        return 2

    findings, images, decorative = [], 0, 0
    for f in files:
        got, n, dec = scan_file(f)
        findings += got
        images += n
        decorative += dec

    if args.json:
        print(json.dumps({"findings": findings, "images": images,
                          "decorative": decorative, "files": len(files)}, indent=2))
    else:
        for f in findings:
            print(f"{f['file']}:{f['line']}  {f['kind']:<16} {f['message']}")
        print(f"{len(findings)} finding(s), {images} image(s), "
              f"{decorative} decorative, across {len(files)} file(s)")
    return 1 if findings else 0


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
