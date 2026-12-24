#!/usr/bin/env python3
"""Score a password policy (not a password) for guess resistance and audit it for weaknesses.

Usage:
  python3 password_policy_score.py --min-length 12 --require-upper --require-digit --require-symbol --history 5 --lockout 5
  python3 password_policy_score.py --min-length 8
  python3 password_policy_score.py --self-test

Prints a 0-100 score and the specific weaknesses found. Exit 0 when score >= 60, 1 below, 2 on bad input.
"""
from __future__ import annotations

import argparse
import math
import sys


def entropy(min_length: int, upper: bool, digit: bool, symbol: bool) -> float:
    pool = 26
    pool += 26 if upper else 0
    pool += 10 if digit else 0
    pool += 32 if symbol else 0
    # First char picks from the pool; if a class is required, at least one char comes from it,
    # which slightly lowers the worst-case entropy. Model the honest lower bound.
    return min_length * math.log2(pool)


def score(min_length: int, upper: bool, digit: bool, symbol: bool, history: int, lockout: int,
          max_age_days: int | None, mfa: bool) -> tuple[int, list[str]]:
    notes: list[str] = []
    s = 0
    s += min(40, min_length * 4)
    if min_length < 12:
        notes.append(f"min length {min_length} < 12")
    s += 10 * sum((upper, digit, symbol))
    if not (upper and digit and symbol):
        notes.append("missing character-class requirement(s)")
    s += 10 if history >= 5 else (5 if history >= 1 else 0)
    if history < 5:
        notes.append(f"password history {history} < 5")
    s += 15 if lockout >= 5 else (8 if lockout >= 1 else 0)
    if lockout < 5:
        notes.append(f"lockout threshold {lockout} < 5 attempts")
    if max_age_days is not None and max_age_days <= 90:
        notes.append("forced rotation <= 90 days encourages weak patterns (prefer no rotation + breach check)")
    if mfa:
        s += 15
    else:
        notes.append("no MFA: a stolen password is fully usable")
    return min(100, s), notes


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--min-length", type=int, default=8)
    ap.add_argument("--require-upper", action="store_true")
    ap.add_argument("--require-digit", action="store_true")
    ap.add_argument("--require-symbol", action="store_true")
    ap.add_argument("--history", type=int, default=0, help="number of previous passwords blocked")
    ap.add_argument("--lockout", type=int, default=0, help="failed attempts before lockout")
    ap.add_argument("--max-age", type=int, default=None, help="forced rotation in days; omit for none")
    ap.add_argument("--mfa", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if min(args.min_length, args.history, args.lockout) < 0 or (args.max_age is not None and args.max_age < 1):
        print("error: values must be non-negative (and --max-age >= 1)", file=sys.stderr)
        return 2
    s, notes = score(args.min_length, args.require_upper, args.require_digit, args.require_symbol,
                     args.history, args.lockout, args.max_age, args.mfa)
    e = entropy(args.min_length, args.require_upper, args.require_digit, args.require_symbol)
    print(f"Min-length worst-case entropy: {e:.1f} bits")
    print(f"Policy score: {s}/100")
    for n in notes:
        print(f"  - {n}")
    if not notes:
        print("  (no weaknesses found)")
    return 0 if s >= 60 else 1


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    s, notes = score(12, True, True, True, 5, 5, None, True)
    assert s == 100 and notes == [], (s, notes)
    s, notes = score(8, False, False, False, 0, 0, None, False)
    assert s == 32 and len(notes) == 5, (s, notes)
    s, _ = score(12, True, True, True, 5, 5, 90, True)
    assert s == 100  # rotation note does not deduct
    assert round(entropy(8, False, False, False), 1) == 37.6
    assert entropy(12, True, True, True) > entropy(12, False, False, False)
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
