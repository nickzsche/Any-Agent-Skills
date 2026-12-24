#!/usr/bin/env python3
"""Simulate a token-bucket rate limiter against a list of request arrival times.

Usage:
  python3 token_bucket.py --rate 5 --burst 10 --at 0 --at 0 --at 0.2 --at 1.5
  python3 token_bucket.py --rate 5 --burst 10 --at 0 --at 0 --at 0 --json
  python3 token_bucket.py --self-test

Outputs per request: ALLOW (no wait) or DELAY with the seconds to wait.
Exit 0 on success, 2 on invalid inputs.
"""
from __future__ import annotations

import argparse
import json
import sys


def simulate(rate: float, burst: float, arrivals: list[float]) -> list[dict]:
    if rate <= 0 or burst < 1:
        raise ValueError("rate must be > 0 and burst must be >= 1")
    tokens, clock = burst, 0.0
    out = []
    for t in arrivals:
        tokens = min(burst, tokens + (t - clock) * rate)
        clock = t
        if tokens >= 1:
            tokens -= 1
            wait = 0.0
        else:
            wait = (1 - tokens) / rate
            clock += wait
            tokens = 0.0
        out.append({"arrival": t, "wait": round(wait, 4), "allowed_at": round(t + wait, 4)})
    return out


def render(rows: list[dict]) -> str:
    lines = ["  arrival   wait   allowed_at   result"]
    for r in rows:
        result = "ALLOW" if r["wait"] == 0 else "DELAY"
        lines.append(f"  {r['arrival']:7.2f}  {r['wait']:5.2f}  {r['allowed_at']:11.2f}   {result}")
    delayed = sum(1 for r in rows if r["wait"] > 0)
    lines.append(f"{len(rows)} requests, {delayed} delayed, max wait {max((r['wait'] for r in rows), default=0):.2f}s")
    return "\n".join(lines)


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    rows = simulate(1, 3, [0, 0, 0, 0])
    assert [r["wait"] for r in rows] == [0, 0, 0, 1], rows
    assert simulate(1, 3, [0, 0, 0, 2])[3]["wait"] == 0  # refilled to full by t=2
    # A delayed request pushes the clock: the next one at the same instant waits behind it
    rows = simulate(2, 1, [0, 0])
    assert rows[1]["wait"] == 0.5, rows
    for bad in (lambda: simulate(0, 1, [0]), lambda: simulate(1, 0, [0])):
        try:
            bad()
        except ValueError:
            pass
        else:
            raise AssertionError("expected ValueError")
    print("token_bucket: self-test passed")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rate", type=float, help="tokens added per second")
    ap.add_argument("--burst", type=float, help="bucket capacity (max simultaneous requests)")
    ap.add_argument("--at", type=float, action="append", default=[], help="request arrival time in seconds (repeatable)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if not a.rate or not a.burst or not a.at:
        ap.error("--rate, --burst and at least one --at are required")
    try:
        rows = simulate(a.rate, a.burst, sorted(a.at))
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(json.dumps(rows, indent=2) if a.json else render(rows))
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
