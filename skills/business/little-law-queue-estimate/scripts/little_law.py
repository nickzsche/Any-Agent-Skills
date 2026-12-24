#!/usr/bin/env python3
"""Little's Law queue calculator: L = λ · W for support desks, CI pipelines, clinics.

Usage: python3 little_law.py --arrival-per-hour 12 --wait-minutes 25 [--json]
       (give any two of arrival rate, concurrency, wait time; the third is derived)
"""
from __future__ import annotations

import argparse
import json


def solve(arrival: float | None, concurrency: float | None, wait: float | None) -> dict:
    given = [v is not None for v in (arrival, concurrency, wait)]
    if sum(given) != 2:
        raise ValueError("give exactly two of --arrival-per-hour, --in-system, --wait-minutes")
    if arrival is None:
        arrival = concurrency / (wait / 60)  # type: ignore[operator]
    elif wait is None:
        wait = concurrency / arrival * 60  # type: ignore[operator]
    else:
        concurrency = arrival * wait / 60
    return {"arrival_per_hour": arrival, "in_system": concurrency, "wait_minutes": wait}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arrival-per-hour", type=float)
    ap.add_argument("--in-system", type=float, help="items/people currently in the system (L)")
    ap.add_argument("--wait-minutes", type=float, help="average time in system (W)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    try:
        r = solve(a.arrival_per_hour, a.in_system, a.wait_minutes)
    except ValueError as e:
        raise SystemExit(str(e))
    if a.json:
        print(json.dumps(r, indent=2))
        return 0
    print("Little's Law  L = λ · W")
    print(f"arrival rate λ   {r['arrival_per_hour']:.2f} / hour")
    print(f"in system L      {r['in_system']:.1f}")
    print(f"time in system W {r['wait_minutes']:.1f} minutes")
    return 0


def _self_test() -> None:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    assert abs(solve(12, None, 25)["in_system"] - 5) < 1e-9
    assert abs(solve(None, 5, 25)["arrival_per_hour"] - 12) < 1e-9
    assert abs(solve(12, 5, None)["wait_minutes"] - 25) < 1e-9
    for args in ((12, 5, 25), (12, None, None), (None, None, None)):
        try:
            solve(*args)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {args}")
    print("self-test ok")


def _file_error(e: OSError, out=None) -> int:
    """One line `error: <file>: <reason>`; return exit code 2."""
    import sys
    print(f"error: {getattr(e, 'filename', None) or e}: {e.strerror or e}",
          file=out if out is not None else sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        import sys

        if "--self-test" in sys.argv:
            _self_test()
        else:
            raise SystemExit(main())
    except OSError as e:
        raise SystemExit(_file_error(e))
