#!/usr/bin/env python3
"""Referral loop K-factor: invites x conversion -> per-cycle growth."""
import argparse
import json
import math


def k_factor(invites, conversion):
    if invites < 0:
        raise ValueError("invites must be >= 0")
    if not 0 <= conversion <= 1:
        raise ValueError("conversion must be between 0 and 1")
    return invites * conversion


def cycles_to_10x(k):
    """Cycles needed for a 10x user base, or None when the loop cannot grow."""
    return math.log(10) / math.log(1 + k) if k > 0 else None


def self_test():
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    assert abs(k_factor(3, 0.2) - 0.6) < 1e-9
    assert k_factor(0, 0.5) == 0
    assert cycles_to_10x(0) is None
    assert abs(cycles_to_10x(1) - math.log(10) / math.log(2)) < 1e-9
    try:
        k_factor(3, 1.5)
    except ValueError:
        pass
    else:
        raise AssertionError("conversion > 1 not rejected")
    print("self-test ok")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--self-test", action="store_true")
    p.add_argument("--invites", type=float)
    p.add_argument("--conversion", type=float)
    p.add_argument("--cycles", type=int, default=0)
    p.add_argument("--json", action="store_true")
    a = p.parse_args()
    if a.self_test:
        return self_test()
    if a.invites is None or a.conversion is None:
        p.error("--invites and --conversion are required")
    k = k_factor(a.invites, a.conversion)
    mult = 1 + k
    c10 = cycles_to_10x(k)
    if a.json:
        print(json.dumps({"k": k, "multiplier": mult, "cycles_to_10x": c10}, indent=2))
        return
    print(f"K-factor         {k:.2f}")
    print(f"cycle multiplier {mult:.2f}x")
    users = 1.0
    for c in range(1, a.cycles + 1):
        users *= mult
        print(f"users after cycle {c}: {users:.2f}")
    print("cycles to 10x     " + (f"{c10:.1f}" if c10 else "never"))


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
