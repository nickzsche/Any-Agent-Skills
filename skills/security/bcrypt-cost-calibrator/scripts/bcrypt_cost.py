#!/usr/bin/env python3
"""Pick a bcrypt work factor from a target hash time and hardware speed.

Usage:
  python3 bcrypt_cost.py --target-ms 250 --cost 12 --ms 180
  python3 bcrypt_cost.py --target-ms 250 --cost 12 --ms 180 --years 3
  python3 bcrypt_cost.py --self-test

--cost/--ms: one measured (work factor, hash time) pair on your hardware.
--years: optional, assumes hardware doubling in speed every N years (default 2).
Exit 2 on bad input.
"""
from __future__ import annotations

import argparse
import json
import math
import sys


def cost_for(target_ms: float, base_cost: int, base_ms: float) -> int:
    # each cost step doubles the time; floor so we never exceed the target
    return base_cost + int(math.floor(math.log2(target_ms / base_ms)))


def projected_ms(cost: int, base_cost: int, base_ms: float) -> float:
    return base_ms * 2 ** (cost - base_cost)


def run(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--target-ms", type=float, help="desired hash time in ms")
    ap.add_argument("--cost", type=int, help="measured bcrypt cost (e.g. 12)")
    ap.add_argument("--ms", type=float, help="measured hash time at that cost")
    ap.add_argument("--years", type=float, help="project hardware speedup over this many years")
    ap.add_argument("--doubling", type=float, default=2.0, help="years per 2x speedup")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(argv)

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if a.self_test:
        assert cost_for(250, 12, 180) == 12   # 250/180 = 1.39 → 0 steps up
        assert cost_for(360, 12, 180) == 13
        assert cost_for(90, 12, 180) == 11
        assert projected_ms(14, 12, 180) == 720
        print("bcrypt_cost: self-test passed")
        return 0

    if a.target_ms is None or a.cost is None or a.ms is None:
        ap.error("--target-ms, --cost and --ms are required")
    try:
        if a.target_ms <= 0 or a.ms <= 0 or a.cost < 4 or a.cost > 31:
            raise ValueError("need positive target-ms/ms and cost in 4..31")
        base_cost, base_ms = a.cost, a.ms
        if a.years is not None:
            if a.years <= 0 or a.doubling <= 0:
                raise ValueError("years and doubling must be > 0")
            speedup = 2 ** (a.years / a.doubling)
            base_ms = base_ms / speedup   # future hardware: same cost hashes faster
        c = cost_for(a.target_ms, base_cost, base_ms)
        ms = projected_ms(c, base_cost, base_ms)
        ms_next = projected_ms(c + 1, base_cost, base_ms)
        r = {"cost": c, "hash_ms": round(ms, 1), "next_cost_ms": round(ms_next, 1),
             "target_ms": a.target_ms, "projected_years": a.years}
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    if a.json:
        print(json.dumps(r, indent=2))
    else:
        print(f"recommended_cost   {r['cost']}")
        print(f"hash_time          {r['hash_ms']} ms  (target {r['target_ms']:.0f} ms)")
        print(f"cost_{c + 1}_time  {r['next_cost_ms']} ms")
        if a.years:
            print(f"projection         hardware {a.years:.0f} years out, {a.doubling:g}-year doubling")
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
