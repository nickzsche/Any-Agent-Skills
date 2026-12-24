#!/usr/bin/env python3
"""Estimate battery runtime under a constant load and the recharge time.

Usage:
  python3 battery_runtime.py --wh 500 --watts 60 [--efficiency 0.9] [--cutoff 0.9]
                             [--charge-watts 100 --from 20]
  python3 battery_runtime.py --self-test

Exit 0 on success, 2 on invalid inputs.
"""
from __future__ import annotations

import argparse
import sys


def runtime_hours(wh: float, watts: float, efficiency: float = 1.0, cutoff: float = 1.0) -> float:
    if wh <= 0 or watts <= 0:
        raise ValueError("wh and watts must be positive")
    if not 0 < efficiency <= 1 or not 0 < cutoff <= 1:
        raise ValueError("efficiency and cutoff must be in (0, 1]")
    return wh * cutoff * efficiency / watts


def recharge_hours(wh: float, charge_watts: float, from_pct: float, efficiency: float = 1.0) -> float:
    if charge_watts <= 0:
        raise ValueError("charge-watts must be positive")
    if not 0 <= from_pct < 100:
        raise ValueError("from must be in [0, 100)")
    return wh * (1 - from_pct / 100) / (charge_watts * efficiency)


def fmt(h: float) -> str:
    mins = round(h * 60)
    return f"{h:.2f} h ({mins // 60}h {mins % 60:02d}m)"


def render(wh, watts, eff, cutoff, charge_w, frm) -> str:
    usable = wh * cutoff
    rt = runtime_hours(wh, watts, eff, cutoff)
    lines = [
        f"Battery: {wh:g} Wh, usable {usable:g} Wh (cutoff {cutoff * 100:g}%)",
        f"Load: {watts:g} W at {eff * 100:g}% conversion efficiency",
        f"Runtime: {fmt(rt)}",
    ]
    if charge_w is not None:
        lines.append(f"Recharge from {frm:g}% at {charge_w:g} W: {fmt(recharge_hours(wh, charge_w, frm, eff))}")
    return "\n".join(lines)


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    assert abs(runtime_hours(500, 60, 0.9, 0.9) - 6.75) < 1e-9
    assert abs(runtime_hours(100, 50) - 2) < 1e-9
    assert abs(recharge_hours(500, 100, 20) - 4) < 1e-9
    assert recharge_hours(500, 100, 99.9) < 0.01
    for bad in (lambda: runtime_hours(0, 10), lambda: runtime_hours(10, 0),
                lambda: runtime_hours(10, 10, 1.5), lambda: recharge_hours(10, 0, 10),
                lambda: recharge_hours(10, 10, 100)):
        try:
            bad()
        except ValueError:
            pass
        else:
            raise AssertionError("expected ValueError")
    print("battery_runtime: self-test passed")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--wh", type=float)
    ap.add_argument("--watts", type=float)
    ap.add_argument("--efficiency", type=float, default=1.0, help="inverter/converter efficiency, default 1.0")
    ap.add_argument("--cutoff", type=float, default=1.0, help="usable fraction of capacity, default 1.0")
    ap.add_argument("--charge-watts", type=float)
    ap.add_argument("--from", dest="from_pct", type=float, default=0, help="state of charge when charging starts, %%")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if a.wh is None or a.watts is None:
        ap.error("--wh and --watts are required")
    try:
        print(render(a.wh, a.watts, a.efficiency, a.cutoff, a.charge_watts, a.from_pct))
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
