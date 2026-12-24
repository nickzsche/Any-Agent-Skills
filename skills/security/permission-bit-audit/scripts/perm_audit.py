#!/usr/bin/env python3
"""Audit a directory tree for risky Unix permission bits.

Usage:
  python3 perm_audit.py /srv/app
  python3 perm_audit.py --include-home ~/.ssh --json
  python3 perm_audit.py --self-test
"""
from __future__ import annotations

import argparse
import json
import os
import stat
import sys
from pathlib import Path

SENSITIVE_NAMES = (".env", ".netrc", ".npmrc", ".pypirc", "id_rsa", "id_ed25519")
SENSITIVE_SUFFIXES = (".pem", ".key", ".p12", ".pfx", ".kdbx")


def is_sensitive(name: str) -> bool:
    low = name.lower()
    return (low in SENSITIVE_NAMES or low.startswith(".env.")
            or low.startswith("id_rsa") or low.startswith("id_ed25519")
            or low.endswith(SENSITIVE_SUFFIXES) or "credential" in low
            or "secret" in low)


def scan(root: Path) -> tuple[list[dict], int]:
    findings: list[dict] = []
    count = 0
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in {".git", "node_modules"}]
        for name in list(dirnames) + filenames:
            p = Path(dirpath) / name
            try:
                st = os.lstat(p)
            except OSError:
                continue
            if stat.S_ISLNK(st.st_mode):
                continue
            count += 1
            mode = stat.S_IMODE(st.st_mode)
            perms = oct(mode)
            kind = "dir" if stat.S_ISDIR(st.st_mode) else "file"
            if mode & stat.S_IWOTH:
                findings.append({"severity": "CRITICAL", "path": str(p),
                                 "mode": perms, "kind": kind,
                                 "issue": "world-writable"})
            if kind == "file" and mode & (stat.S_ISUID | stat.S_ISGID):
                bit = "setuid" if mode & stat.S_ISUID else "setgid"
                findings.append({"severity": "WARN", "path": str(p),
                                 "mode": perms, "kind": kind, "issue": bit})
            if kind == "file" and is_sensitive(name) and mode & stat.S_IROTH:
                findings.append({"severity": "WARN", "path": str(p),
                                 "mode": perms, "kind": kind,
                                 "issue": "secret file world-readable"})
    return findings, count


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("root", nargs="?", type=Path, default=Path("."))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if args.self_test:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "open.txt").write_text("x")
            os.chmod(d / "open.txt", 0o666)
            (d / "env").mkdir()
            os.chmod(d / "env", 0o777)
            (d / "suid").write_text("x")
            os.chmod(d / "suid", 0o4755)
            (d / ".env").write_text("X=1")
            os.chmod(d / ".env", 0o644)
            (d / "clean.txt").write_text("x")
            os.chmod(d / "clean.txt", 0o600)
            findings, count = scan(d)
            issues = {(Path(f["path"]).name, f["issue"]) for f in findings}
            assert ("open.txt", "world-writable") in issues, issues
            assert ("env", "world-writable") in issues
            assert ("suid", "setuid") in issues
            assert (".env", "secret file world-readable") in issues, issues
            assert ("clean.txt", "world-writable") not in issues
            assert count == 5, count
            crit = [f for f in findings if f["severity"] == "CRITICAL"]
            assert len(crit) == 2, crit
        print("self-test ok")
        return 0

    if not args.root.is_dir():
        print(f"error: not a directory: {args.root}", file=sys.stderr)
        return 2
    findings, count = scan(args.root)
    if args.json:
        print(json.dumps({"findings": findings, "paths_scanned": count}, indent=2))
    else:
        for f in findings:
            print(f"{f['severity']:<8} {f['mode']:<7} {f['issue']:<26} {f['path']}")
        print(f"{len(findings)} finding(s) in {count} path(s) under {args.root}")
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
