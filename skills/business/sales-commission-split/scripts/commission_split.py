#!/usr/bin/env python3
"""Split a deal's commission pool across people by percentage, after an optional draw recovery.

Usage:
  python3 commission_split.py --deal 24000 --rate 0.10 --splits AE:60,SE:25,CS:15 [--draw 0] [--json]
  python3 commission_split.py --self-test
"""
from __future__ import annotations

import argparse
import json


def split_pool(deal: float, rate: float, splits: str, draw: float = 0.0) -> dict:
    if deal < 0 or rate < 0:
        raise ValueError("deal and rate must be >= 0")
    if draw < 0:
        raise ValueError("draw must be >= 0")
    pairs = []
    for part in splits.split(","):
        if not part.strip():
            continue
        who, _, pct = part.partition(":")
        if not who.strip() or not pct.strip():
            raise ValueError(f"bad split '{part}', expected NAME:PERCENT")
        pairs.append((who.strip(), float(pct)))
    if not pairs:
        raise ValueError("no splits given")
    if any(p < 0 for _, p in pairs):
        raise ValueError("split percentages must be >= 0")
    total_pct = sum(p for _, p in pairs)
    if abs(total_pct - 100) > 1e-6:
        raise ValueError(f"split percentages sum to {total_pct:g}, expected 100")

    gross = deal * rate
    pool = max(0.0, gross - draw)
    shares = [{"name": n, "percent": p, "amount": round(pool * p / 100.0, 2)} for n, p in pairs]
    paid = round(sum(s["amount"] for s in shares), 2)
    return {
        "deal": deal,
        "gross_pool": round(gross, 2),
        "draw_recovered": round(min(draw, gross), 2),
        "net_pool": round(pool, 2),
        "shares": shares,
        "distributed": paid,
        "remainder": round(pool - paid, 2),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--deal", type=float)
    ap.add_argument("--rate", type=float, help="commission rate as a decimal, 0.10 = 10%")
    ap.add_argument("--splits", help="NAME:PERCENT pairs, comma separated, must sum to 100")
    ap.add_argument("--draw", type=float, default=0.0, help="recoverable draw taken out of the pool first")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if a.self_test:
        r = split_pool(24000, 0.10, "AE:60,SE:25,CS:15")
        assert r["gross_pool"] == 2400.0 and r["net_pool"] == 2400.0, r
        assert [s["amount"] for s in r["shares"]] == [1440.0, 600.0, 360.0], r
        d = split_pool(24000, 0.10, "AE:60,SE:25,CS:15", draw=400)
        assert d["draw_recovered"] == 400.0 and d["net_pool"] == 2000.0, d
        assert [s["amount"] for s in d["shares"]] == [1200.0, 500.0, 300.0], d
        big = split_pool(1000, 0.10, "AE:100", draw=500)
        assert big["net_pool"] == 0.0 and big["distributed"] == 0.0, big
        for bad in ("AE:60,SE:30", "AE:110", "garbage", ""):
            try:
                split_pool(1000, 0.1, bad)
                raise AssertionError(f"expected ValueError for {bad!r}")
            except ValueError:
                pass
        print("self-test ok")
        return 0

    missing = [k for k in ("deal", "rate", "splits") if getattr(a, k) in (None, "")]
    if missing:
        ap.error("missing required args: " + ", ".join(missing))
    r = split_pool(a.deal, a.rate, a.splits, a.draw)
    if a.json:
        print(json.dumps(r, indent=2))
        return 0
    print("Commission split")
    print(f"deal              {r['deal']:.2f}")
    print(f"gross pool        {r['gross_pool']:.2f}")
    if r["draw_recovered"]:
        print(f"draw recovered    {r['draw_recovered']:.2f}")
    print(f"net pool          {r['net_pool']:.2f}")
    for s in r["shares"]:
        print(f"  {s['name']:<16} {s['percent']:>5.1f}%  {s['amount']:>10.2f}")
    print(f"distributed       {r['distributed']:.2f}")
    if r["remainder"]:
        print(f"rounding left     {r['remainder']:.2f}")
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
