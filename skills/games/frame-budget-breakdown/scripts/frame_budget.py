#!/usr/bin/env python3
"""Split a per-frame millisecond budget across named systems.

Usage: python3 frame_budget.py --fps 60 render=4.2 physics=1.5 ai=0.8 [--json] [--self-test]
"""
from __future__ import annotations

import argparse
import json


def budget(fps: float, costs: dict[str, float]) -> dict:
    if fps <= 0:
        raise ValueError("fps must be positive")
    total = 1000.0 / fps
    used = sum(costs.values())
    rows = sorted(costs.items(), key=lambda kv: -kv[1])
    return {
        "frame_ms": round(total, 3),
        "used_ms": round(used, 3),
        "remaining_ms": round(total - used, 3),
        "on_budget": used <= total,
        "slowest": rows[0][0] if rows else None,
        "rows": [{"system": k, "ms": v, "pct": round(100 * v / total, 1)} for k, v in rows],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fps", type=float, default=60)
    ap.add_argument("costs", nargs="*", help="name=ms entries")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return _self_test()
    try:
        costs = {}
        for c in a.costs:
            name, _, ms = c.rpartition("=")
            if not name or not ms:
                raise ValueError(f"bad cost entry '{c}', expected name=ms")
            costs[name] = float(ms)
        r = budget(a.fps, costs)
    except ValueError as e:
        raise SystemExit(str(e))
    if a.json:
        print(json.dumps(r, indent=2))
        return 0
    print(f"frame {r['frame_ms']} ms @ {a.fps:g} fps | used {r['used_ms']} | remaining {r['remaining_ms']} ms")
    for row in r["rows"]:
        print(f"  {row['system']:<12}{row['ms']:>7.2f} ms  {row['pct']:>5.1f}%")
    print("OK" if r["on_budget"] else "OVER BUDGET")
    return 0


def _self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    r = budget(60, {"render": 4.2, "physics": 1.5, "ai": 0.8})
    assert r["frame_ms"] == 16.667 and r["used_ms"] == 6.5, r
    assert abs(r["remaining_ms"] - 10.167) < 1e-3 and r["on_budget"] and r["slowest"] == "render"
    assert not budget(120, {"render": 10})["on_budget"]
    try:
        budget(0, {})
        raise AssertionError("fps 0 accepted")
    except ValueError:
        pass
    print("frame budget self-test ok")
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
