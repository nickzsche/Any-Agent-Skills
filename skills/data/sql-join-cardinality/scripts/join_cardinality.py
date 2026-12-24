#!/usr/bin/env python3
"""Predict the row count of a JOIN from the key profiles of both tables.

Usage:
  python3 join_cardinality.py --left "orders:1000:customer_id:900" --right "customers:900:id:900"
  python3 join_cardinality.py --self-test

Table spec: name:rows:key_column:distinct_keys. Inner join on left.key = right.key.
Row count is estimated as sum over shared keys of (left multiplicity * right multiplicity),
assuming keys are uniformly distributed. Exit 0 normally, 2 on bad input.
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass


@dataclass
class Table:
    name: str
    rows: int
    key: str
    distinct: int


def parse(spec: str) -> Table:
    parts = spec.split(":")
    if len(parts) != 4:
        raise ValueError(f"bad table spec {spec!r}: expected name:rows:key:distinct")
    name, rows, key, distinct = parts
    try:
        r, d = int(rows), int(distinct)
    except ValueError as e:
        raise ValueError(f"non-numeric rows/distinct in {spec!r}") from e
    if not name or not key or r < 0 or d < 0 or d > r:
        raise ValueError(f"bad table spec {spec!r}")
    return Table(name, r, key, d)


def estimate(left: Table, right: Table, shared_fraction: float = 1.0) -> dict:
    """Uniform-distribution estimate. shared_fraction = share of left keys that exist in right."""
    if left.distinct == 0 or right.distinct == 0:
        return {"rows": 0, "fanout": 1.0, "matched_keys": 0}
    matched = int(min(left.distinct, right.distinct) * shared_fraction)
    l_mult = left.rows / left.distinct
    r_mult = right.rows / right.distinct
    rows = round(matched * l_mult * r_mult)
    return {"rows": rows, "fanout": round(l_mult * r_mult, 2), "matched_keys": matched}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--left", help="name:rows:key:distinct")
    ap.add_argument("--right", help="name:rows:key:distinct")
    ap.add_argument("--shared", type=float, default=1.0, help="fraction of left keys present in right (0..1)")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if not (args.left and args.right):
        ap.error("--left and --right are required")
    try:
        l, r = parse(args.left), parse(args.right)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if not 0 <= args.shared <= 1:
        print("error: --shared must be between 0 and 1", file=sys.stderr)
        return 2
    est = estimate(l, r, args.shared)
    print(f"Estimated inner join rows: {est['rows']}")
    print(f"Matched keys: {est['matched_keys']}")
    print(f"Rows per matched key (fan-out): {est['fanout']}")
    if est["fanout"] > 2:
        print(f"WARNING: {r.name} has {est['fanout']} rows per {l.name} key on average; expect duplication of {l.name} rows")
    if est["rows"] > l.rows * 3:
        print("WARNING: join output is more than 3x the left table; check for a missing join condition")
    return 0


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    orders = Table("orders", 1000, "customer_id", 900)
    customers = Table("customers", 900, "id", 900)
    e = estimate(orders, customers)
    assert e["rows"] == 1000 and e["fanout"] == 1.11, e
    # Many-to-many: 100 tags x 100 posts on 10 shared keys -> 10 * 10 * 10 = 1000
    posts = Table("posts", 100, "tag_id", 10)
    tags = Table("tags", 100, "id", 10)
    assert estimate(posts, tags)["rows"] == 1000
    # Half the keys missing on the right
    assert estimate(orders, customers, 0.5)["rows"] == 500
    assert estimate(Table("a", 0, "k", 0), customers)["rows"] == 0
    for bad in ("x:1:k", "x:abc:k:1", "x:5:k:9", "x:5::1"):
        try:
            parse(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {bad!r}")
    print("self-test OK")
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
