#!/usr/bin/env python3
"""Scan source files for weak hash and cipher algorithms.

Usage:
  python3 weak_hash_scan.py PATH [--ext .py,.js]
  python3 weak_hash_scan.py --self-test
Exit 1 when any hit is found.
"""
from __future__ import annotations

import argparse
import re
import sys
import tempfile
from pathlib import Path

PATTERNS = [
    ("MD5", re.compile(r"hashlib\.md5\s*\(")),
    ("MD5", re.compile(r"createHash\(\s*['\"]md5['\"]", re.I)),
    ("MD5", re.compile(r"MessageDigest\.getInstance\(\s*['\"]MD5['\"]", re.I)),
    ("MD5", re.compile(r"\bMD5\.new\s*\(|\bmd5\.New\s*\(|md5\.Sum\s*\(")),
    ("MD5", re.compile(r"\bmd5\s*\(")),
    ("SHA-1", re.compile(r"hashlib\.sha1\s*\(")),
    ("SHA-1", re.compile(r"createHash\(\s*['\"]sha1['\"]", re.I)),
    ("SHA-1", re.compile(r"MessageDigest\.getInstance\(\s*['\"]SHA-?1['\"]", re.I)),
    ("SHA-1", re.compile(r"\bsha1\.(?:New|Sum)\s*\(")),
    ("DES", re.compile(r"\bDES\.new\s*\(|\bdes\.NewCipher\s*\(|Cipher\.getInstance\(\s*['\"]DES")),
    ("RC4", re.compile(r"\bRC4\b|rc4\.NewCipher\s*\(")),
]
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", "vendor"}
DEFAULT_EXT = {".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".go", ".rb", ".php", ".cs", ".kt", ".c", ".cpp", ".rs"}


def scan_file(path: Path) -> list[tuple[int, str, str]]:
    hits: list[tuple[int, str, str]] = []
    try:
        lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
    except OSError:
        return hits
    for n, line in enumerate(lines, start=1):
        for label, rx in PATTERNS:
            if rx.search(line):
                hits.append((n, label, line.strip()[:100]))
                break
    return hits


def scan_dir(root: Path, exts: set[str]) -> list[tuple[Path, int, str, str]]:
    out: list[tuple[Path, int, str, str]] = []
    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.suffix.lower() not in exts:
            continue
        if any(part in SKIP_DIRS for part in p.relative_to(root).parts):
            continue
        for n, label, snippet in scan_file(p):
            out.append((p, n, label, snippet))
    return out


def selftest() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "a.py").write_text("import hashlib\nh = hashlib.md5(b'x')\n", encoding="utf-8")
        (root / "ok.py").write_text("import hashlib\nh = hashlib.sha256(b'x')\n", encoding="utf-8")
        (root / "web.js").write_text("crypto.createHash('sha1').update(x)\n", encoding="utf-8")
        hits = scan_dir(root, DEFAULT_EXT)
        assert [(h[0].name, h[2]) for h in hits] == [("a.py", "MD5"), ("web.js", "SHA-1")], hits
    print("self-test ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("path", nargs="?")
    ap.add_argument("--ext", help="comma-separated extensions, e.g. .py,.js")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return selftest()
    if not a.path:
        ap.error("path required")
    root = Path(a.path)
    if not root.exists():
        raise FileNotFoundError(2, "No such file or directory", a.path)
    exts = {e.strip().lower() for e in a.ext.split(",")} if a.ext else DEFAULT_EXT
    hits = scan_dir(root, exts) if root.is_dir() else [(root, n, l, s) for n, l, s in scan_file(root)]
    for p, n, label, snippet in hits:
        print(f"{p}:{n}: [{label}] {snippet}")
    print(f"\n{len(hits)} weak-hash hits")
    return 1 if hits else 0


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
