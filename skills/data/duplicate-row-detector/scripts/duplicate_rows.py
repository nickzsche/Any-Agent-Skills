#!/usr/bin/env python3
"""Find exact and near-duplicate rows in a CSV.

Exact duplicates: every column identical after trimming whitespace.
Near duplicates (--key): same normalised key columns (lowercased, trimmed,
inner whitespace collapsed) but differing other columns.

Usage:
  python3 duplicate_rows.py data.csv [--key email] [--json]
  python3 duplicate_rows.py --self-test
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import defaultdict


def norm(v: str | None) -> str:
    return re.sub(r"\s+", " ", (v or "").strip()).lower()


def analyse(rows: list[dict], key: str | None) -> dict:
    exact: dict[tuple, list[int]] = defaultdict(list)
    for i, r in enumerate(rows, start=2):  # +2: header is line 1
        exact[tuple((k, norm(v)) for k, v in r.items())].append(i)
    exact_dupes = {str(v[0]): v[1:] for v in exact.values() if len(v) > 1}

    near: dict[str, list[dict]] = {}
    if key:
        keys = [k.strip() for k in key.split(",")]
        groups: dict[tuple[str, ...], list[dict]] = defaultdict(list)
        for i, r in enumerate(rows, start=2):
            groups[tuple(norm(r.get(k)) for k in keys)].append({"line": i, "row": r})
        near = {
            " | ".join(k): g for k, g in groups.items() if len(g) > 1 and k != ("",) * len(keys)
        }
    return {
        "rows": len(rows),
        "exact_groups": exact_dupes,
        "near_groups": near,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("csv_path", nargs="?")
    ap.add_argument("--key", help="comma-separated key columns for near-duplicate grouping")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if a.self_test:
        rows = [
            {"id": "1", "email": "A@x.com", "name": "Ann"},
            {"id": "2", "email": " a@x.com ", "name": "Ann B"},
            {"id": "3", "email": "b@x.com", "name": "Bob"},
            {"id": "3", "email": "b@x.com", "name": "Bob"},
            {"id": "5", "email": "c@x.com", "name": "Cy"},
        ]
        res = analyse(rows, "email")
        assert res["rows"] == 5, res
        assert len(res["exact_groups"]) == 1, res["exact_groups"]
        assert res["exact_groups"] == {"4": [5]}, res["exact_groups"]
        assert len(res["near_groups"]) == 2, res["near_groups"]
        assert res["near_groups"]["a@x.com"][0]["line"] == 2
        assert analyse(rows, None)["near_groups"] == {}
        print("self-test ok")
        return 0

    if not a.csv_path:
        ap.error("csv path is required")
    with open(a.csv_path, newline="", encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    res = analyse(rows, a.key)
    if a.json:
        print(json.dumps(res, indent=2))
    else:
        print(f"Duplicate row scan: {a.csv_path}")
        print(f"rows              {res['rows']}")
        print(f"exact groups      {len(res['exact_groups'])}")
        for first, dupes in list(res["exact_groups"].items())[:20]:
            print(f"  line {first} repeated at {dupes}")
        if a.key:
            print(f"key               {a.key}")
            print(f"near-dup groups   {len(res['near_groups'])}")
            for k, g in list(res["near_groups"].items())[:20]:
                lines = ", ".join(str(x["line"]) for x in g)
                print(f"  {k!r} -> lines {lines}")
    return 1 if res["exact_groups"] or res["near_groups"] else 0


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
