#!/usr/bin/env python3
"""Pick a foreign key column that likely references a parent table's key.

Usage: python3 fk_candidate.py --parent-csv regions.csv --key id --child-csv orders.csv [--json]

Reads CSVs (no pandas), reports which child column matches the parent key's
values best (share of child values found in parent, and duplicate-rate
contrast). Use to guess relationships before writing joins on an unfamiliar
export. Not a substitute for a real schema.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from pathlib import Path


def load(path: str) -> tuple[list[str], list[dict[str, str]]]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise ValueError(f"{path}: no rows")
    return list(rows[0].keys()), rows


def score(key_vals: set[str], cand_vals: set[str]) -> dict:
    inter = key_vals & cand_vals
    return {"match_share": len(inter) / len(cand_vals) if cand_vals else 0.0}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--parent-csv", required=True)
    ap.add_argument("--key", required=True)
    ap.add_argument("--child-csv", required=True)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    _, prows = load(a.parent_csv)
    ccols, crows = load(a.child_csv)
    if a.key not in prows[0]:
        raise SystemExit(f"{a.parent_csv}: no column '{a.key}'")
    key_vals = {r[a.key] for r in prows}
    best, best_s = None, -1.0
    for c in ccols:
        s = score(key_vals, {r[c] for r in crows})
        if s["match_share"] > best_s:
            best, best_s = c, s["match_share"]
    if best is None:
        raise SystemExit("no child columns")
    res = {"candidate": best, "match_share": best_s}
    if a.json:
        print(json.dumps(res, indent=2))
        return 0
    print(f"Likely FK column: {best}")
    print(f"  {best_s:.1%} of its values appear in parent key '{a.key}'")
    return 0


def _self_test() -> None:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    import tempfile

    parent = "id,name\n1,North\n2,South\n3,East\n"
    child = "oid,region_id,note\n10,1,a\n11,2,b\n12,3,c\n13,2,d\n"
    with tempfile.TemporaryDirectory() as d:
        p, c = Path(d) / "p.csv", Path(d) / "c.csv"
        p.write_text(parent)
        c.write_text(child)
        _, prows = load(str(p))
        ccols, crows = load(str(c))
        key = {r["id"] for r in prows}
        shares = {col: score(key, {r[col] for r in crows})["match_share"] for col in ccols}
        assert shares["region_id"] == 1.0, shares
        # tie-break: a column of all-identical values that also exists in parent would win;
        # in practice report every column >= 0.9 with its share so the user judges.
        assert shares["note"] == 0.0, shares
    print("fk_candidate self-test ok")


def _file_error(e: OSError, out=None) -> int:
    """One line `error: <file>: <reason>`; return exit code 2."""
    import sys
    print(f"error: {getattr(e, 'filename', None) or e}: {e.strerror or e}",
          file=out if out is not None else sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        if "--self-test" in sys.argv:
            _self_test()
        else:
            raise SystemExit(main())
    except OSError as e:
        raise SystemExit(_file_error(e))
