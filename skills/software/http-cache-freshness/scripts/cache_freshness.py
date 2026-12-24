#!/usr/bin/env python3
"""Compute HTTP cache freshness for responses with Cache-Control and Age.

Usage:
  python3 cache_freshness.py --max-age 60 --age 10
  python3 cache_freshness.py --max-age 60 --age 70 --swr 30 --sie 300 --json
  python3 cache_freshness.py --self-test

Reports FRESH / SERVE_STALE_WHILE_REVALIDATING / STALE_IF_ERROR / STALE
plus how many seconds the response stays usable as-is.
Exit 0 on success, 2 on invalid inputs.
"""
from __future__ import annotations

import argparse
import json
import sys


def classify(max_age: float, age: float, swr: float = 0, sie: float = 0) -> dict:
    if max_age < 0 or age < 0:
        raise ValueError("max_age and age must be >= 0")
    remaining = max_age - age
    if remaining > 0:
        state, usable_for = "FRESH", remaining
    elif swr and -remaining <= swr:
        state, usable_for = "SERVE_STALE_WHILE_REVALIDATING", swr + remaining
    elif sie and -remaining <= sie:
        state, usable_for = "STALE_IF_ERROR", sie + remaining
    else:
        state, usable_for = "STALE", 0.0
    return {"age": age, "fresh_for": max(0.0, remaining), "state": state,
            "usable_for": usable_for}


def run(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--max-age", type=float, help="Cache-Control: max-age (or s-maxage) in seconds")
    ap.add_argument("--age", type=float, default=0,
                    help="Age header value in seconds (0 if absent)")
    ap.add_argument("--swr", type=float, default=0,
                    help="stale-while-revalidate seconds (0 if absent)")
    ap.add_argument("--sie", type=float, default=0,
                    help="stale-if-error seconds (0 if absent)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(argv)

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if a.self_test:
        assert classify(60, 10)["state"] == "FRESH"
        assert classify(60, 10)["usable_for"] == 50
        assert classify(60, 70)["state"] == "STALE"
        assert classify(60, 70, swr=30)["state"] == "SERVE_STALE_WHILE_REVALIDATING"
        assert classify(60, 70, swr=30)["usable_for"] == 20
        assert classify(60, 70, sie=300)["state"] == "STALE_IF_ERROR"
        assert classify(60, 400, sie=300)["state"] == "STALE"
        print("cache_freshness: self-test passed")
        return 0

    if a.max_age is None:
        ap.error("--max-age is required")
    try:
        r = classify(a.max_age, a.age, a.swr, a.sie)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    if a.json:
        print(json.dumps(r, indent=2))
    else:
        print(f"age           {r['age']:.0f}s")
        print(f"fresh_for     {r['fresh_for']:.0f}s")
        print(f"usable_for    {r['usable_for']:.0f}s")
        print(f"state         {r['state']}")
    return 0


def _file_error(e: OSError, out=None) -> int:
    """One line `error: <file>: <reason>`; return exit code 2."""
    import sys
    print(f"error: {getattr(e, 'filename', None) or e}: {e.strerror or e}",
          file=out if out is not None else sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        sys.exit(run())
    except OSError as e:
        raise SystemExit(_file_error(e))
