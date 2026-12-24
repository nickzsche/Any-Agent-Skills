#!/usr/bin/env python3
"""Turn conventional commit lines into grouped, user-facing changelog markdown.

Usage:
  python3 changelog_from_commits.py commits.txt [--version 1.4.0] [--date YYYY-MM-DD] [--include-all]
  python3 changelog_from_commits.py --self-test

Input: one commit subject per line (`type(scope)!: summary`), like `git log --oneline`
stripped of the hash. Exit 0 on success, 2 if no file or unreadable.
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import date
from pathlib import Path

LINE = re.compile(r"^(?P<type>[a-zA-Z]+)(?:\((?P<scope>[^)]*)\))?(?P<bang>!)?:\s*(?P<summary>.+)$")
SECTIONS = [
    ("feat", "Features"),
    ("fix", "Fixes"),
    ("perf", "Performance"),
    ("refactor", "Refactoring"),
    ("docs", "Documentation"),
]
SKIP_DEFAULT = {"chore", "test", "ci", "build", "style"}


def parse_line(line: str) -> dict | None:
    m = LINE.match(line.strip())
    if not m:
        return None
    return {
        "type": m.group("type").lower(),
        "scope": (m.group("scope") or "").strip(),
        "breaking": bool(m.group("bang")),
        "summary": m.group("summary").strip().rstrip("."),
    }


def group(entries: list[dict], include_all: bool = False) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {"Breaking Changes": [], "Features": [], "Fixes": [],
                                  "Performance": [], "Refactoring": [], "Documentation": [],
                                  "Other": []}
    title_for = dict(SECTIONS)
    for entry in entries:
        if entry["breaking"]:
            out["Breaking Changes"].append(entry)
            continue
        if entry["type"] in title_for:
            out[title_for[entry["type"]]].append(entry)
        elif include_all:
            out["Other"].append(entry)
    return {k: v for k, v in out.items() if v}


def render(entries: list[dict], version: str | None = None, when: str | None = None,
           include_all: bool = False) -> str:
    when = when or date.today().isoformat()
    heading = f"## {version} - {when}" if version else f"## {when}"
    lines = [f"# Changelog", "", heading, ""]
    for section, items in group(entries, include_all).items():
        lines.append(f"### {section}")
        for item in items:
            scope = f"**{item['scope']}:** " if item["scope"] else ""
            lines.append(f"- {scope}{item['summary']}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    sample = [
        "feat(api)!: drop v1 endpoints",
        "feat(search): add phrase filter",
        "fix(upload): handle empty file",
        "perf: cache user lookups",
        "docs: update install steps",
        "chore(deps): bump requests",
        "random non-conventional subject",
    ]
    parsed = [e for e in (parse_line(l) for l in sample) if e]
    assert len(parsed) == 6
    assert parsed[0]["breaking"] and parsed[0]["scope"] == "api"
    out = render(parsed, "1.4.0", "2027-01-10")
    assert "### Breaking Changes" in out
    assert "- **api:** drop v1 endpoints" in out
    assert "### Features" in out and "add phrase filter" in out
    assert "### Fixes" in out and "handle empty file" in out
    assert "### Performance" in out
    assert "bump requests" not in out  # chore skipped by default
    out_all = render(parsed, include_all=True)
    assert "bump requests" in out_all
    assert "1.4.0 - 2027-01-10" in out
    print("self-test ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("commits", nargs="?")
    ap.add_argument("--version")
    ap.add_argument("--date")
    ap.add_argument("--include-all", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if not args.commits:
        ap.print_help()
        return 2
    try:
        text = Path(args.commits).read_text(encoding="utf-8")
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    entries = [e for e in (parse_line(l) for l in text.splitlines()) if e]
    if not entries:
        print("no conventional commits found (expected 'type(scope): summary')", file=sys.stderr)
        return 2
    print(render(entries, args.version, args.date, args.include_all), end="")
    return 0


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
