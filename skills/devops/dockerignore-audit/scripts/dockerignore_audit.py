#!/usr/bin/env python3
"""Audit a .dockerignore against common leaks and show what a path list would include.

Usage:
  python3 dockerignore_audit.py .dockerignore [--paths candidate-paths.txt] [--json]
  python3 dockerignore_audit.py --self-test

Implements the practical subset of Docker ignore syntax: comments, ! negation,
trailing-slash directory patterns, *, ?, and **. Exit 0 when no warnings, 1 when
sensitive or heavy paths are not ignored, 2 on unreadable input.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import sys
from pathlib import Path

SENSITIVE = [".git", ".env", ".env.local", "id_rsa", "node_modules", "__pycache__"]
HEAVY = ["node_modules", "__pycache__", ".venv", "venv", ".pytest_cache", "dist", "build"]


def compile_pattern(raw: str) -> re.Pattern:
    pattern = raw.strip()
    dir_only = pattern.endswith("/")
    pattern = pattern.strip("/")
    # translate glob to regex
    out = []
    i = 0
    while i < len(pattern):
        c = pattern[i]
        if c == "*":
            if pattern[i : i + 2] == "**":
                out.append(".*")
                i += 2
                if i < len(pattern) and pattern[i] == "/":
                    out.append("/?")
                    i += 1
                continue
            out.append("[^/]*")
        elif c == "?":
            out.append("[^/]")
        else:
            out.append(re.escape(c))
        i += 1
    body = "".join(out)
    prefix = "^" if "/" in pattern else "(^|.*/)"
    suffix = "(/.*)?$" if dir_only else "(/.*)?$"
    return re.compile(prefix + body + suffix)


def load_rules(text: str) -> list[tuple[bool, re.Pattern]]:
    rules: list[tuple[bool, re.Pattern]] = []
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip() if line.strip().startswith("#") else line.strip()
        if not line:
            continue
        negate = line.startswith("!")
        if negate:
            line = line[1:].strip()
        if not line:
            continue
        rules.append((negate, compile_pattern(line)))
    return rules


def is_ignored(rules: list[tuple[bool, re.Pattern]], path: str) -> bool:
    path = path.strip("/")
    ignored = False
    for negate, rx in rules:
        if rx.search(path):
            ignored = not negate
    return ignored


def audit(rules: list[tuple[bool, re.Pattern]], paths: list[str] | None = None) -> dict:
    probes = []
    for p in SENSITIVE:
        probes.append((p, is_ignored(rules, p)))
    suggestions = []
    for p in SENSITIVE + HEAVY:
        if not is_ignored(rules, p):
            suggestions.append(p)
    # dedupe while keeping order
    seen = set()
    unignored = []
    for p in suggestions:
        if p not in seen:
            seen.add(p)
            unignored.append(p)
    included = []
    if paths:
        for path in paths:
            if not is_ignored(rules, path):
                included.append(path)
    return {"probes": probes, "not_ignored": unignored, "included": included}


def render(res: dict, paths_given: bool) -> str:
    lines = []
    for name, ignored in res["probes"]:
        lines.append(f"{'ignored ' if ignored else 'INCLUDED'}  {name}")
    if res["not_ignored"]:
        lines.append("not ignored (add to .dockerignore): " + ", ".join(res["not_ignored"]))
    else:
        lines.append(".dockerignore covers all checked paths")
    if paths_given:
        lines.append("would be sent to build:")
        lines.extend(f"  {p}" for p in res["included"]) if res["included"] else lines.append("  (nothing)")
    return "\n".join(lines)


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    rules = load_rules(
        "# deps and vcs\n"
        ".git\n"
        "node_modules/\n"
        "*.log\n"
        "secrets/\n"
        "!secrets/README.md\n"
        "**/__pycache__/\n"
    )
    assert is_ignored(rules, ".git") and is_ignored(rules, ".git/config")
    assert is_ignored(rules, "node_modules/react/index.js")
    assert is_ignored(rules, "app/debug.log")
    assert is_ignored(rules, "secrets/prod.key")
    assert not is_ignored(rules, "secrets/README.md")
    assert is_ignored(rules, "pkg/__pycache__/x.pyc")
    assert not is_ignored(rules, "src/app.py")
    res = audit(rules, ["src/app.py", ".env", ".git/config", "node_modules/x.js"])
    assert ".env" in res["not_ignored"]
    assert ".git" not in res["not_ignored"] and "node_modules" not in res["not_ignored"]
    assert res["included"] == ["src/app.py", ".env"], res["included"]
    assert "INCLUDED  .env" in render(res, True)
    print("self-test ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("dockerignore", nargs="?")
    ap.add_argument("--paths")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if not args.dockerignore:
        ap.print_help()
        return 2
    try:
        rules = load_rules(Path(args.dockerignore).read_text(encoding="utf-8"))
        paths = None
        if args.paths:
            paths = [l.strip() for l in Path(args.paths).read_text(encoding="utf-8").splitlines() if l.strip()]
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    res = audit(rules, paths)
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        print(render(res, paths is not None))
    return 1 if res["not_ignored"] else 0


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
