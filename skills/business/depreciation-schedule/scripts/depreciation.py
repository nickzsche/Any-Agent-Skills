#!/usr/bin/env python3
"""Depreciation schedule: straight-line and declining-balance with SL switch.

Usage:
  python3 depreciation.py --cost 12000 --salvage 2000 --life 5
  python3 depreciation.py --cost 12000 --salvage 2000 --life 5 --method declining --json
  python3 depreciation.py --self-test
"""
from __future__ import annotations

import argparse
import json
import sys

METHODS = ("both", "straight-line", "declining")


def _r2(x: float) -> float:
    return round(x + 1e-9, 2)


def straight_line(cost: float, salvage: float, life: int) -> list[dict]:
    if life < 1:
        raise ValueError("life must be at least 1 year")
    if salvage < 0 or cost < 0 or salvage > cost:
        raise ValueError("require 0 <= salvage <= cost")
    annual = _r2((cost - salvage) / life)
    rows = []
    opening = cost
    for year in range(1, life + 1):
        if year == life:
            dep = _r2(opening - salvage)
        else:
            dep = min(annual, _r2(opening - salvage))
        closing = _r2(opening - dep)
        rows.append({"year": year, "opening": _r2(opening),
                     "depreciation": dep, "closing": closing})
        opening = closing
    return rows


def declining(cost: float, salvage: float, life: int,
              factor: float = 2.0) -> list[dict]:
    """Declining balance, switching to straight-line when that is larger."""
    if life < 1:
        raise ValueError("life must be at least 1 year")
    if salvage < 0 or cost < 0 or salvage > cost:
        raise ValueError("require 0 <= salvage <= cost")
    rate = factor / life
    rows = []
    opening = cost
    for year in range(1, life + 1):
        remaining = _r2(opening - salvage)
        if remaining <= 0:
            dep = 0.0
        else:
            ddb = _r2(opening * rate)
            sl = _r2(remaining / (life - year + 1))
            dep = min(max(ddb, sl), remaining)
        closing = _r2(opening - dep)
        if year == life:
            closing = salvage
            dep = _r2(opening - salvage)
        rows.append({"year": year, "opening": _r2(opening),
                     "depreciation": _r2(dep), "closing": closing})
        opening = closing
    return rows


def render(rows: list[dict], title: str) -> str:
    lines = [title, "Year  Opening   Depreciation  Closing"]
    for r in rows:
        lines.append(f"{r['year']:<5} {r['opening']:>9.2f} {r['depreciation']:>13.2f}"
                     f" {r['closing']:>9.2f}")
    total = _r2(sum(r["depreciation"] for r in rows))
    lines.append(f"Total depreciation {total:.2f}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cost", type=float, default=12000.0)
    ap.add_argument("--salvage", type=float, default=2000.0)
    ap.add_argument("--life", type=int, default=5, help="useful life in years")
    ap.add_argument("--method", choices=METHODS, default="both")
    ap.add_argument("--factor", type=float, default=2.0,
                    help="declining balance factor (2.0 = double declining)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if args.self_test:
        sl = straight_line(12000, 2000, 5)
        assert [r["depreciation"] for r in sl] == [2000, 2000, 2000, 2000, 2000]
        assert sl[-1]["closing"] == 2000
        assert _r2(sum(r["depreciation"] for r in sl)) == 10000
        ddb = declining(12000, 2000, 5)
        assert [r["depreciation"] for r in ddb] == [4800, 2880, 1728, 592, 0], ddb
        assert all(r["closing"] >= 2000 for r in ddb)
        assert ddb[-1]["closing"] == 2000
        assert _r2(sum(r["depreciation"] for r in ddb)) == 10000
        # salvage equal to cost: nothing to depreciate
        assert all(r["depreciation"] == 0 for r in declining(5000, 5000, 3))
        for bad in ((12000, -1, 5), (1000, 2000, 5), (1000, 0, 0)):
            try:
                declining(*bad)
            except ValueError:
                pass
            else:  # pragma: no cover
                raise AssertionError(f"should reject {bad}")
        print("self-test ok")
        return 0

    try:
        out = {}
        if args.method in ("both", "straight-line"):
            out["straight-line"] = straight_line(args.cost, args.salvage, args.life)
        if args.method in ("both", "declining"):
            out["declining"] = declining(args.cost, args.salvage, args.life,
                                         args.factor)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps({"cost": args.cost, "salvage": args.salvage,
                          "life": args.life, "schedules": out}, indent=2))
        return 0

    print(f"Depreciation schedule: cost {args.cost:.2f}, salvage {args.salvage:.2f}, "
          f"life {args.life} years")
    if "straight-line" in out:
        print()
        print(render(out["straight-line"], "Straight-line"))
    if "declining" in out:
        print()
        label = f"Declining balance ({args.factor:g}x, switch to straight-line)"
        print(render(out["declining"], label))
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
