#!/usr/bin/env python3
"""Project cash runway month by month from balance, burn and burn growth.

Usage:
  python3 runway.py --balance 50000 --burn 4000 [--growth 0] [--months 36] [--json]
  python3 runway.py --self-test

burn      = net cash leaving per month (positive = losing money)
growth    = fractional change in burn per month (0.05 = burn grows 5%/month;
            negative = burn shrinking). Runway ends when balance <= 0.
"""
from __future__ import annotations

import argparse
import json
import sys


def project(balance: float, burn: float, growth: float, months: int) -> list[dict]:
    if balance <= 0 or months < 1:
        raise ValueError("balance must be > 0 and months >= 1")
    out = []
    b, m_burn = balance, burn
    for m in range(1, months + 1):
        end = b - m_burn
        out.append({"month": m, "burn": round(m_burn, 2), "end_balance": round(end, 2)})
        b = end
        m_burn = m_burn * (1 + growth)
        if b <= 0:
            break
    return out


def runway_months(proj: list[dict]) -> float | None:
    last = proj[-1]
    if last["end_balance"] > 0:
        return None
    prev = proj[-2]["end_balance"] if len(proj) > 1 else None
    if prev is None:
        return 0.0
    return len(proj) - 1 + prev / (prev - last["end_balance"])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--balance", type=float)
    ap.add_argument("--burn", type=float)
    ap.add_argument("--growth", type=float, default=0.0)
    ap.add_argument("--months", type=int, default=36)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if args.self_test:
        p = project(10000, 2500, 0, 12)
        assert [r["end_balance"] for r in p] == [7500, 5000, 2500, 0], p
        assert runway_months(p) == 4.0, runway_months(p)
        p = project(10000, 1000, 0.1, 12)
        assert p[-1]["month"] < 12 and runway_months(p) is not None, p
        p = project(10000, 100, 0, 12)
        assert runway_months(p) is None, p
        print("self-test ok")
        return 0

    if args.balance is None or args.burn is None:
        ap.error('--balance and --burn are required')
    try:
        proj = project(args.balance, args.burn, args.growth, args.months)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    rm = runway_months(proj)
    if args.json:
        print(json.dumps({"months": proj, "runway_months": rm}, indent=2))
        return 0
    print(f"{'Month':>5}  {'Burn':>12}  {'End balance':>14}")
    for r in proj:
        print(f"{r['month']:>5}  {r['burn']:>12,.2f}  {r['end_balance']:>14,.2f}")
    if rm is None:
        print(f"Runway: > {len(proj)} months (cash left {proj[-1]['end_balance']:,.2f})")
    else:
        print(f"Runway: {rm:.1f} months")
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
