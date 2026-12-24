#!/usr/bin/env python3
"""Rate a helical compression spring (k = G·d⁴ / (8·D³·n)) in N/mm and lbf/in.

Usage:
  python3 spring_rate.py --wire-d 2 --mean-d 20 --active-coils 8 [--material steel]
  python3 spring_rate.py --self-test

wire-d       wire diameter d [mm]
mean-d       mean coil diameter D [mm]
active-coils number of active coils n (ends closed: total coils - 1.5 to -2)
material     steel (G=79.3 GPa, default), stainless (69.0), phosphor-bronze (44.7),
             titanium (41.4)
Also prints spring index C = D/d; C < 5 or C > 12 is flagged (hard to make / unstable).
"""
from __future__ import annotations

import argparse
import json
import sys

G = {"steel": 79.3e3, "stainless": 69.0e3, "phosphor-bronze": 44.7e3, "titanium": 41.4e3}
N_PER_LBF = 4.4482216152605  # N/mm -> lbf/in: divide by N_PER_LBF then *25.4


def rate(d: float, D: float, n: float, material: str = "steel") -> dict:
    if d <= 0 or D <= 0 or n <= 0:
        raise ValueError("wire-d, mean-d and active-coils must be > 0")
    if material not in G:
        raise ValueError(f"unknown material '{material}'; choose from {sorted(G)}")
    C = D / d
    k = G[material] * d ** 4 / (8 * D ** 3 * n)  # N/mm
    return {"index_C": round(C, 2), "rate_N_per_mm": round(k, 4),
            "rate_lbf_per_in": round(k / N_PER_LBF * 25.4, 4),
            "index_warning": C < 5 or C > 12}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--wire-d", type=float)
    ap.add_argument("--mean-d", type=float)
    ap.add_argument("--active-coils", type=float)
    ap.add_argument("--material", default="steel", choices=sorted(G))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if args.self_test:
        r = rate(2, 20, 8)
        # G*d^4/(8*D^3*n) = 79300*16/(8*8000*8) = 2.4781 N/mm
        assert abs(r["rate_N_per_mm"] - 2.4781) < 1e-3, r
        assert not r["index_warning"], r
        r = rate(2, 8, 8)
        assert r["index_C"] == 4 and r["index_warning"], r
        assert abs(rate(2, 20, 8, "stainless")["rate_N_per_mm"] / 2.4781 - 69 / 79.3) < 1e-4
        print("self-test ok")
        return 0

    if None in (args.wire_d, args.mean_d, args.active_coils):
        ap.error('--wire-d, --mean-d and --active-coils are required')
    try:
        r = rate(args.wire_d, args.mean_d, args.active_coils, args.material)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(r, indent=2))
        return 0
    print(f"Spring index C = D/d      : {r['index_C']}")
    print(f"Spring rate k             : {r['rate_N_per_mm']} N/mm")
    print(f"                          : {r['rate_lbf_per_in']} lbf/in")
    if r["index_warning"]:
        print("Warning: C outside 5-12 (C<5 hard to wind, C>12 prone to buckling).")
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
