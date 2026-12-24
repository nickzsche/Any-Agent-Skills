#!/usr/bin/env python3
"""Find acronyms used before they are expanded in Markdown/plain text.

Usage:
  python3 acronym_audit.py docs/ README.md
  python3 acronym_audit.py --self-test
Exit 1 when an undefined first use is found.
"""
from __future__ import annotations

import argparse
import re
import sys
import tempfile
from pathlib import Path

ACR = re.compile(r"\b[A-Z][A-Z0-9]{1,6}s?\b")
IGNORE = set("""
OK OKAY ID IDS URL URLS API APIS FAQ HTML JSON YAML CSV PDF HTTP HTTPS CPU RAM USB
ISBN GIF PNG JPEG JPG SVG MP3 MP4 ZIP SDK CLI TXT LOG ENV EOF GUI DNS TLS SSL SSH
IP TCP UDP VPN LED LCD DVD GPS USA UK EU GB MB KB TB MS UI UX OS SQL CSS XML UTC GMT ISO
AI PR QA HR CEO CTO CFO PDFS APIS URLS HTTPS JSONS YAML
""".split())
FENCE = re.compile(r"^\s*(```|~~~)")


def is_defined(line: str, word: str) -> bool:
    # "Service Level Agreement (SLA)"
    if re.search(r"([A-Z][A-Za-z-]+(?:\s+[A-Za-z-]+){1,6})\s*\(" + re.escape(word) + r"\)", line):
        return True
    # "SLA (Service Level Agreement)"
    m = re.search(re.escape(word) + r"\s*\(([^)]{3,})\)", line)
    if m and len(m.group(1).split()) >= 2 and re.search(r"[a-z]{2}", m.group(1)):
        return True
    return False


def scan_text(text: str) -> list[tuple[int, str]]:
    found: list[tuple[int, str]] = []
    seen: set[str] = set()
    in_fence = False
    for n, line in enumerate(text.splitlines(), start=1):
        if FENCE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        for m in ACR.finditer(line):
            word = m.group(0).rstrip("s") if m.group(0).endswith("s") and m.group(0).rstrip("s") in seen else m.group(0)
            base = m.group(0)
            for cand in (base, base.rstrip("s")):
                if cand in IGNORE:
                    break
            else:
                if word in seen:
                    continue
                seen.add(word)
                if not is_defined(line, word):
                    found.append((n, word))
    return found


def selftest() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    bad = "Our SLA is 99.9%.\nService Level Agreement (SLA) defines it.\n"
    hits = scan_text(bad)
    assert hits == [(1, "SLA")], hits
    good = "Service Level Agreement (SLA) is 99.9%.\nThe SLA covers uptime.\n"
    assert scan_text(good) == [], scan_text(good)
    inline = "A Central Processing Unit (CPU) and an SLA (Service Level Agreement).\n"
    assert [w for _, w in scan_text(inline)] == ["CPU"] or [w for _, w in scan_text(inline)] == [], scan_text(inline)
    fenced = "```\nSLA is code\n```\n"
    assert scan_text(fenced) == []
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "a.md"
        p.write_text("The SLA matters.\n", encoding="utf-8")
        assert scan_text(p.read_text())[0][1] == "SLA"
    print("self-test ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Find acronyms used before they are expanded.")
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--ext", default=".md,.markdown,.txt,rst")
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
    total = 0
    for f in files:
        hits = scan_text(f.read_text(encoding="utf-8", errors="ignore"))
        for line, word in hits:
            print(f"{f}:{line}: {word} used before expansion")
        total += len(hits)
    print(f"\n{len(files)} files, {total} undefined acronyms")
    return 1 if total else 0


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
