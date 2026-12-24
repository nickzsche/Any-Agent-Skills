#!/usr/bin/env python3
"""Tabulate an exponential backoff schedule with jitter, worst-case and expected waits.

Usage:
  python3 retry_backoff.py --attempts 6 --base 0.5 --multiplier 2 --max-wait 8 --jitter full
  python3 retry_backoff.py --self-test

Jitter modes: none, full (0..w), equal (w/2..w), decorrelated (base..prev*multiplier).
Exit 0 on success, 2 on invalid inputs.
"""
from __future__ import annotations

import argparse
import sys


def schedule(attempts: int, base: float, mult: float, max_wait: float, jitter: str) -> list[dict]:
    if attempts < 1 or base <= 0 or mult <= 1 or max_wait <= 0:
        raise ValueError("attempts >= 1, base > 0, multiplier > 1, max-wait > 0 required")
    if jitter not in ("none", "full", "equal", "decorrelated"):
        raise ValueError("jitter must be none, full, equal or decorrelated")
    rows = []
    w, prev_high = base, base
    for attempt in range(1, attempts):
        w = min(w, max_wait)
        if jitter == "none":
            lo, hi = w, w
        elif jitter == "full":
            lo, hi = 0.0, w
        elif jitter == "equal":
            lo, hi = w / 2, w
        else:
            lo, hi = base, min(prev_high * mult, max_wait)
        rows.append({"after_attempt": attempt, "lo": lo, "hi": hi, "exp": (lo + hi) / 2})
        prev_high = hi if jitter == "decorrelated" else w
        w *= mult
    worst = 0.0
    for r in rows:
        worst += r["hi"]
        r["worst_total"] = worst
    return rows


def render(rows: list[dict], attempts: int, jitter: str) -> str:
    lines = [f"{attempts} attempts, {jitter} jitter:", "After attempt  Wait range (s)   Expected (s)   Worst total (s)"]
    for r in rows:
        lines.append(
            f"{r['after_attempt']:>13}  {r['lo']:>6.2f}–{r['hi']:<6.2f}  {r['exp']:>11.2f}  {r['worst_total']:>16.2f}")
    lines.append(f"Worst-case total wait: {rows[-1]['worst_total']:.2f} s; "
                 f"expected total: {sum(r['exp'] for r in rows):.2f} s" if rows else "No waits (single attempt)")
    return "\n".join(lines)


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    rows = schedule(6, 0.5, 2, 8, "full")
    assert [r["hi"] for r in rows] == [0.5, 1, 2, 4, 8]
    assert all(r["lo"] == 0 for r in rows)
    assert abs(rows[-1]["worst_total"] - 15.5) < 1e-9
    assert abs(sum(r["exp"] for r in rows) - 7.75) < 1e-9
    assert schedule(1, 1, 2, 10, "none") == []
    d = schedule(4, 0.5, 2, 10, "decorrelated")
    assert [(r["lo"], r["hi"]) for r in d] == [(0.5, 1), (0.5, 2), (0.5, 4)]
    try:
        schedule(3, 1, 1, 10, "none")
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError")
    print("retry_backoff: self-test passed")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--attempts", type=int, default=5)
    ap.add_argument("--base", type=float, default=0.5)
    ap.add_argument("--multiplier", type=float, default=2)
    ap.add_argument("--max-wait", type=float, default=30)
    ap.add_argument("--jitter", default="full")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    try:
        print(render(schedule(a.attempts, a.base, a.multiplier, a.max_wait, a.jitter), a.attempts, a.jitter))
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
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
