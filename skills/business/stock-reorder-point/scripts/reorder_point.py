#!/usr/bin/env python3
"""Compute safety stock and reorder point from lead-time demand variability.

Usage: python3 reorder_point.py --daily 40 --lead-days 7 --daily-std 8 [--service 95] [--json] [--self-test]
"""
from __future__ import annotations

import argparse
import json
import math

Z = {90: 1.2816, 95: 1.6449, 97.5: 1.9600, 98: 2.0537, 99: 2.3263, 99.9: 3.0902}


def z_for(service: float) -> float:
    if service in Z:
        return Z[service]
    if not 50 < service < 100:
        raise ValueError("service level must be in (50, 100)")
    # Acklam's rational approximation, |err| < 1.15e-9
    p = service / 100
    a = [-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02,
         1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00]
    b = [-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02,
         6.680131188771972e+01, -1.328068155288572e+01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00,
         -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00,
         3.754408661907416e+00]
    if p < 0.02425:
        q = math.sqrt(-2 * math.log(p))
        return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / (
            (((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)
    if p <= 0.97575:
        q = p - 0.5
        r = q * q
        return (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / (
            ((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1)
    q = math.sqrt(-2 * math.log(1 - p))
    return -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / (
        (((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)


def reorder(daily: float, lead_days: float, daily_std: float, service: float = 95) -> dict:
    if daily < 0 or lead_days <= 0 or daily_std < 0:
        raise ValueError("daily demand/std must be >= 0 and lead time > 0")
    z = z_for(service)
    lead_demand = daily * lead_days
    safety = z * daily_std * math.sqrt(lead_days)
    return {
        "z": round(z, 4),
        "lead_time_demand": round(lead_demand, 2),
        "safety_stock": round(safety, 2),
        "reorder_point": round(lead_demand + safety, 2),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--daily", type=float, help="mean daily demand")
    ap.add_argument("--lead-days", type=float)
    ap.add_argument("--daily-std", type=float, help="std dev of daily demand")
    ap.add_argument("--service", type=float, default=95, help="service level %, default 95")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return _self_test()
    if None in (a.daily, a.lead_days, a.daily_std):
        raise SystemExit("--daily, --lead-days and --daily-std are required")
    try:
        r = reorder(a.daily, a.lead_days, a.daily_std, a.service)
    except ValueError as e:
        raise SystemExit(str(e))
    if a.json:
        print(json.dumps(r, indent=2))
        return 0
    print(f"lead-time demand {r['lead_time_demand']} + safety stock {r['safety_stock']} (z={r['z']})")
    print(f"reorder point {r['reorder_point']} units")
    return 0


def _self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    r = reorder(40, 7, 8)
    assert abs(r["lead_time_demand"] - 280) < 1e-9
    assert abs(r["safety_stock"] - 34.82) < 0.01 and abs(r["reorder_point"] - 314.82) < 0.01, r
    assert abs(z_for(99.5) - 2.5758) < 1e-3  # interpolated between table points
    assert reorder(40, 7, 0)["reorder_point"] == 280  # no variability -> no buffer
    try:
        reorder(40, 7, 8, service=50)
        raise AssertionError("service 50 accepted")
    except ValueError:
        pass
    print("reorder point self-test ok")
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
