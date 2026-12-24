#!/usr/bin/env python3
"""Suggest the next semantic version from conventional commits.

Usage:
  python3 semver_bump.py commits.txt --current 1.4.2
  git log v1.4.2..HEAD --format=%s | python3 semver_bump.py - --current 1.4.2
  python3 semver_bump.py --self-test
"""
from __future__ import annotations

import argparse
import re
import sys

CONV = re.compile(r"^([a-z]+)(?:\([^)]*\))?(!)?:\s")
BREAKING = re.compile(r"^(?:[a-z]+(?:\([^)]*\))?)?!:\s")


def bump(messages: list[str]) -> tuple[str, dict[str, int]]:
    counts = {"breaking": 0, "feat": 0, "other": 0}
    for m in messages:
        m = m.strip()
        if not m:
            continue
        if BREAKING.match(m) or "BREAKING CHANGE:" in m:
            counts["breaking"] += 1
        elif (c := CONV.match(m)) and c.group(1) == "feat":
            counts["feat"] += 1
        else:
            counts["other"] += 1
    if counts["breaking"]:
        return "major", counts
    if counts["feat"]:
        return "minor", counts
    return "patch", counts


def next_version(current: str, level: str) -> str:
    parts = current.lstrip("v").split(".")
    if len(parts) != 3 or not all(p.isdigit() for p in parts):
        raise ValueError(f"not a semver x.y.z: {current}")
    major, minor, patch = map(int, parts)
    if level == "major":
        return f"{major + 1}.0.0"
    if level == "minor":
        return f"{major}.{minor + 1}.0"
    return f"{major}.{minor}.{patch + 1}"


def selftest() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    assert bump(["feat: add export"])[0] == "minor"
    assert bump(["feat: add export", "fix: typo"])[0] == "minor"
    assert bump(["fix: typo", "chore: bump deps"])[0] == "patch"
    assert bump(["feat!: drop v1"])[0] == "major"
    assert bump(["refactor: x\n\nBREAKING CHANGE: api changed"])[0] == "major"
    assert bump(["docs: readme"])[1] == {"breaking": 0, "feat": 0, "other": 1}
    assert next_version("1.4.2", "minor") == "1.5.0"
    assert next_version("1.4.2", "major") == "2.0.0"
    assert next_version("1.4.2", "patch") == "1.4.3"
    assert next_version("v0.9.9", "patch") == "0.9.10"
    try:
        next_version("1.4", "patch")
    except ValueError:
        pass
    else:
        raise AssertionError("bad version accepted")
    print("self-test ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("path", nargs="?")
    ap.add_argument("--current", help="current version, e.g. 1.4.2")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return selftest()
    if not a.path:
        ap.error("commits file required (or '-' for stdin)")
    text = sys.stdin.read() if a.path == "-" else open(a.path, encoding="utf-8").read()
    messages = [line for line in text.splitlines() if line.strip()]
    if not messages:
        print("no commits")
        return 0
    level, counts = bump(messages)
    print(f"commits          {len(messages)}")
    print(f"breaking         {counts['breaking']}")
    print(f"features         {counts['feat']}")
    print(f"other            {counts['other']}")
    print(f"bump             {level}")
    if a.current:
        print(f"current          {a.current}")
        print(f"suggested        {next_version(a.current, level)}")
    return 0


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
