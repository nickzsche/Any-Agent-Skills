#!/usr/bin/env python3
"""Report TODO/FIXME/HACK comments in a git repo with their age from blame.

Usage:
  python3 todo_age.py [--root .] [--older-than 90] [--json]
  python3 todo_age.py --self-test
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path

MARKER = re.compile(r"(TODO|FIXME|HACK|XXX)\b[: ]?(.*)")
SKIP_DIRS = {".git", "node_modules", "vendor", "__pycache__", "dist", "build"}


def git(root: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=True).stdout


def scan(root: Path, older_than: int) -> dict:
    tracked = git(root, "ls-files").splitlines()
    today = dt.date.today()
    items, errors = [], []
    for rel in tracked:
        p = root / rel
        if any(part in SKIP_DIRS for part in p.parts) or not p.is_file():
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        hits = [(i, m) for i, line in enumerate(text.splitlines(), 1) for m in [MARKER.search(line)] if m]
        if not hits:
            continue
        try:
            blame = git(root, "blame", "--line-porcelain", "--", rel)
        except subprocess.CalledProcessError:
            errors.append(rel)
            continue
        dates: dict[int, dt.date] = {}
        authors: dict[int, str] = {}
        cur_line = 0
        for line in blame.splitlines():
            if line.startswith("author "):
                authors[cur_line] = line[7:]
            elif line.startswith("author-time "):
                ts = int(line.split()[1])
                dates[cur_line] = dt.datetime.fromtimestamp(ts, dt.timezone.utc).date()
            elif line.startswith("\t"):
                pass
            else:
                parts = line.split()
                if len(parts) >= 3 and parts[2].isdigit():
                    cur_line = int(parts[2])
        for lineno, m in hits:
            when = dates.get(lineno)
            age = (today - when).days if when else None
            items.append({
                "file": rel,
                "line": lineno,
                "marker": m.group(1),
                "text": m.group(2).strip()[:80],
                "author": authors.get(lineno, "?"),
                "date": when.isoformat() if when else None,
                "age_days": age,
                "stale": age is not None and age > older_than,
            })
    items.sort(key=lambda x: (-(x["age_days"] or 0), x["file"], x["line"]))
    return {
        "root": str(root),
        "todos": items,
        "stale": [i for i in items if i["stale"]],
        "older_than_days": older_than,
        "errors": errors,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--older-than", type=int, default=90)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if a.self_test:
        import os
        import tempfile

        env = dict(os.environ, GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="t@example.com",
                   GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="t@example.com",
                   GIT_AUTHOR_DATE="2020-01-01T00:00:00Z", GIT_COMMITTER_DATE="2020-01-01T00:00:00Z")
        with tempfile.TemporaryDirectory() as td:
            r = Path(td)
            subprocess.run(["git", "init", "-q", str(r)], check=True, env=env)
            (r / "a.py").write_text("# TODO: remove legacy path\nx = 1\n")
            subprocess.run(["git", "-C", str(r), "add", "a.py"], check=True, env=env)
            subprocess.run(["git", "-C", str(r), "commit", "-qm", "init"], check=True, env=env)
            res = scan(r, 90)
            assert len(res["todos"]) == 1, res
            t = res["todos"][0]
            assert t["file"] == "a.py" and t["line"] == 1 and t["marker"] == "TODO", t
            assert t["age_days"] > 365 and t["stale"], t
            assert t["author"] == "Test", t
        print("self-test ok")
        return 0

    try:
        res = scan(Path(a.root), a.older_than)
    except subprocess.CalledProcessError as e:
        print(f"not a git repo or git failed: {e.stderr.strip()}", file=sys.stderr)
        return 2
    if a.json:
        print(json.dumps(res, indent=2))
    else:
        print(f"TODO age report: {res['root']} (stale > {a.older_than}d)")
        print(f"todos   {len(res['todos'])}")
        print(f"stale   {len(res['stale'])}")
        for t in res["todos"][:25]:
            age = f"{t['age_days']}d" if t["age_days"] is not None else "?"
            print(f"  {'!' if t['stale'] else ' '} {t['file']}:{t['line']} [{t['marker']}] {age:>6} {t['author']}: {t['text']}")
        if len(res["todos"]) > 25:
            print(f"  ... {len(res['todos']) - 25} more")
    return 1 if res["stale"] else 0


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
