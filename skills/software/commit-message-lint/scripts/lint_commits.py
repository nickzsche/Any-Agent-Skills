#!/usr/bin/env python3
"""Lint commit messages for common conventions.

Usage:
  python3 lint_commits.py messages.txt     # commit blocks separated by a line of '---'
  python3 lint_commits.py - < messages.txt
  python3 lint_commits.py --self-test
"""
from __future__ import annotations

import argparse
import re
import sys

WIP = ("wip", "fixup!", "squash!")
BANNED = ("adds ", "added ", "fixes ", "fixed ", "updates ", "updated ", "changes ", "changed ", "removes ", "removed ")


def lint(msg: str) -> list[str]:
    issues: list[str] = []
    lines = msg.strip("\n").split("\n")
    if not lines[0].strip():
        return ["empty message"]
    subject = lines[0].rstrip()
    if len(subject) > 72:
        issues.append(f"subject is {len(subject)} chars (max 72)")
    if subject.endswith("."):
        issues.append("subject ends with a period")
    low = subject.lower()
    for w in WIP:
        if low.startswith(w):
            issues.append("subject looks like a WIP/squash marker")
            break
    for b in BANNED:
        if re.match(r"^(?:[a-z]+(?:\([^)]*\))?!?:\s*)?" + re.escape(b), low):
            issues.append(f"subject uses '{b.strip()}' instead of imperative mood")
            break
    if len(lines) > 1:
        if lines[1].strip():
            issues.append("line 2 must be blank before the body")
        for i, line in enumerate(lines[2:], start=3):
            if len(line) > 72:
                issues.append(f"body line {i} is {len(line)} chars (max 72)")
    return issues


def parse_blocks(text: str) -> list[str]:
    blocks: list[str] = []
    cur: list[str] = []
    for line in text.splitlines():
        if line.strip() == "---":
            blocks.append("\n".join(cur))
            cur = []
        else:
            cur.append(line)
    if any(l.strip() for l in cur):
        blocks.append("\n".join(cur))
    return blocks


def selftest() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    assert lint("Add webhook signature check\n\nVerify HMAC in constant time.") == []
    assert any("period" in i for i in lint("Fix the bug."))
    assert any("imperative" in i for i in lint("fixes the bug"))
    assert any("imperative" in i for i in lint("feat: added export button"))
    assert any("WIP" in i for i in lint("WIP: half done"))
    assert any("blank" in i for i in lint("Add thing\nno blank line"))
    assert any("max 72" in i for i in lint("x" * 80))
    assert any("max 72" in i for i in lint("Add thing\n\n" + "y" * 80))
    assert lint("") == ["empty message"]
    assert parse_blocks("a\n---\nb\n---\n") == ["a", "b"]
    print("self-test ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("path", nargs="?")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return selftest()
    if not a.path:
        ap.error("messages file required (or '-' for stdin)")
    text = sys.stdin.read() if a.path == "-" else open(a.path, encoding="utf-8").read()
    blocks = parse_blocks(text)
    bad = 0
    for n, msg in enumerate(blocks, start=1):
        issues = lint(msg)
        subject = (msg.strip("\n").split("\n")[0] or "(empty)")[:60]
        if issues:
            bad += 1
            print(f"commit {n}: {subject}")
            for i in issues:
                print(f"  - {i}")
        else:
            print(f"commit {n}: ok ({subject})")
    print(f"\n{len(blocks)} commits, {bad} with issues")
    return 1 if bad else 0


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
