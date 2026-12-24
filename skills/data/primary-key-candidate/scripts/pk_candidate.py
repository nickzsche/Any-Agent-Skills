#!/usr/bin/env python3
"""Check whether a CSV column can be a primary key.

Usage: python3 pk_candidate.py data.csv --column id [--json] [--self-test]
"""
from __future__ import annotations

import argparse
import csv
import json
import sys


def check(values: list[str], column: str) -> dict:
    non_empty = [v for v in values if v.strip()]
    uniq = len(set(non_empty))
    return {
        "column": column,
        "rows": len(values),
        "empty": len(values) - len(non_empty),
        "unique": uniq,
        "duplicates": len(non_empty) - uniq,
        "usable_as_pk": len(non_empty) == len(values) and uniq == len(values),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("path", nargs="?")
    ap.add_argument("--column", help="column name (or 0-based index)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return _self_test()
    if not a.path or a.column is None:
        ap.error("path and --column are required")
    f = sys.stdin if a.path == "-" else open(a.path, newline="", encoding="utf-8")
    with f:
        rows = list(csv.reader(f))
    if not rows:
        raise SystemExit("empty file")
    header = rows[0]
    idx = header.index(a.column) if a.column in header else int(a.column)
    if idx < 0 or idx >= len(header):
        raise SystemExit(f"column '{a.column}' not found")
    values = [r[idx] if idx < len(r) else "" for r in rows[1:]]
    r = check(values, header[idx])
    if a.json:
        print(json.dumps(r, indent=2))
        return 0
    print(f"{r['rows']} rows | unique {r['unique']} | empty {r['empty']} | duplicates {r['duplicates']}")
    print(f"usable as primary key: {'yes' if r['usable_as_pk'] else 'no'}")
    return 0


def _self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    assert check(["1", "2", "3"], "id")["usable_as_pk"]
    r = check(["1", "2", "2", "", "3"], "id")
    assert r["duplicates"] == 1 and r["empty"] == 1 and not r["usable_as_pk"], r
    assert not check(["", ""], "id")["usable_as_pk"]
    print("pk candidate self-test ok")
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
