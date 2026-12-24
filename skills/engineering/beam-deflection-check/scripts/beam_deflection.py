#!/usr/bin/env python3
"""Maximum deflection of a simple beam vs the span/limit serviceability check.

Usage:
  python3 beam_deflection.py --support simply-supported --load uniform --span 6 \
      --w 10 --e 200 --i 8000
  python3 beam_deflection.py --support cantilever --load point-tip --span 2 \
      --p 5 --e 200 --i 1200 --limit-ratio 250
  python3 beam_deflection.py --self-test

Units: span m, w kN/m, p kN, E GPa, I cm^4. Output deflection in mm.
Exit 0 if deflection <= span/limit-ratio else 1; 2 on invalid input.
"""
from __future__ import annotations

import argparse
import sys

SUPPORTS = {
    # (support, load) -> coefficient k for delta = k * load * L^n / (E I)
    ("simply-supported", "uniform"): ("5/384", 4),
    ("simply-supported", "point-center"): ("1/48", 3),
    ("cantilever", "uniform"): ("1/8", 4),
    ("cantilever", "point-tip"): ("1/3", 3),
}
COEF = {"5/384": 5 / 384, "1/48": 1 / 48, "1/8": 1 / 8, "1/3": 1 / 3}


def compute(support: str, load: str, span: float, e_gpa: float, i_cm4: float,
            w: float = 0.0, p: float = 0.0, limit_ratio: float = 360) -> dict:
    key = (support, load)
    if key not in SUPPORTS:
        raise ValueError(f"unsupported combo: {support}/{load}")
    if span <= 0 or e_gpa <= 0 or i_cm4 <= 0 or limit_ratio <= 0:
        raise ValueError("span, E, I and limit-ratio must be positive")
    if load == "uniform" and w <= 0:
        raise ValueError("--w must be positive for uniform load")
    if load.startswith("point") and p <= 0:
        raise ValueError("--p must be positive for point load")
    coef_name, power = SUPPORTS[key]
    e_pa = e_gpa * 1e9
    i_m4 = i_cm4 * 1e-8
    if load == "uniform":
        delta_m = COEF[coef_name] * (w * 1000) * span ** power / (e_pa * i_m4)
    else:
        delta_m = COEF[coef_name] * (p * 1000) * span ** power / (e_pa * i_m4)
    delta_mm = delta_m * 1000
    limit_mm = span * 1000 / limit_ratio
    return {
        "delta_mm": delta_mm, "limit_mm": limit_mm, "ratio": span * 1000 / delta_mm,
        "ok": delta_mm <= limit_mm, "limit_ratio": limit_ratio,
        "formula": f"{coef_name} * load * L^{power} / (E*I)",
    }


def render(res: dict) -> str:
    verdict = "PASS" if res["ok"] else "FAIL"
    return (
        f"Formula: delta = {res['formula']}\n"
        f"Max deflection: {res['delta_mm']:.2f} mm  (L/{res['ratio']:.0f})\n"
        f"Allowable (L/{res['limit_ratio']:g}): {res['limit_mm']:.2f} mm -> {verdict}"
    )


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    # Simply supported, uniform: delta = 5 w L^4 / (384 E I)
    r = compute("simply-supported", "uniform", 6.0, 200, 8000, w=10)
    assert abs(r["delta_mm"] - 10.546875) < 1e-4, r
    assert abs(r["limit_mm"] - 6000 / 360) < 1e-6 and r["ok"]
    # Simply supported, center point load: delta = P L^3 / (48 E I)
    r2 = compute("simply-supported", "point-center", 6.0, 200, 8000, p=20)
    assert abs(r2["delta_mm"] - (20e3 * 6**3 / (48 * 200e9 * 8e-5)) * 1000) < 1e-6
    # Cantilever tip load is 16x the simply-supported center load for same P,L,EI
    c = compute("cantilever", "point-tip", 6.0, 200, 8000, p=20)
    assert abs(c["delta_mm"] / r2["delta_mm"] - 16) < 1e-9
    # Cantilever uniform: delta = w L^4 / (8 E I) -> 9.6x the simply supported sag
    cu = compute("cantilever", "uniform", 6.0, 200, 8000, w=10)
    assert abs(cu["delta_mm"] / r["delta_mm"] - 9.6) < 1e-9
    # Stiffness doubled halves deflection; longer span fails the limit
    stiff = compute("simply-supported", "uniform", 6.0, 200, 16000, w=10)
    assert abs(stiff["delta_mm"] * 2 - r["delta_mm"]) < 1e-9
    long = compute("simply-supported", "uniform", 12.0, 200, 2000, w=10)
    assert not long["ok"]
    assert "PASS" in render(r) and "FAIL" in render(long)
    for bad in [
        dict(support="simply-supported", load="uniform", span=6, e_gpa=200, i_cm4=8000, w=0),
        dict(support="fixed-fixed", load="uniform", span=6, e_gpa=200, i_cm4=8000, w=5),
        dict(support="cantilever", load="point-tip", span=-1, e_gpa=200, i_cm4=8000, p=5),
    ]:
        try:
            compute(**bad)
            raise AssertionError(f"should raise: {bad}")
        except ValueError:
            pass
    print("self-test ok")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--support", choices=["simply-supported", "cantilever"], required=False)
    ap.add_argument("--load", choices=["uniform", "point-center", "point-tip"], required=False)
    ap.add_argument("--span", type=float, help="span in metres")
    ap.add_argument("--w", type=float, default=0.0, help="uniform load kN/m")
    ap.add_argument("--p", type=float, default=0.0, help="point load kN")
    ap.add_argument("--e", type=float, default=200.0, help="Young's modulus GPa")
    ap.add_argument("--i", type=float, help="second moment of area cm^4")
    ap.add_argument("--limit-ratio", type=float, default=360.0, help="allowable span/ratio")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        self_test()
        return 0
    missing = [n for n, v in (("--support", args.support), ("--load", args.load),
                              ("--span", args.span), ("--i", args.i)) if v is None]
    if missing:
        ap.error("required: " + ", ".join(missing))
    try:
        res = compute(args.support, args.load, args.span, args.e, args.i,
                      w=args.w, p=args.p, limit_ratio=args.limit_ratio)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(render(res))
    return 0 if res["ok"] else 1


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
