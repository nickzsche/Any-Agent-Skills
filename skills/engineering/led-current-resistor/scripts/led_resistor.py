#!/usr/bin/env python3
"""Pick the series resistor for an LED from supply voltage, forward drop and target current.

Usage:
  python3 led_resistor.py --supply-v 5 --forward-v 2.0 --current-ma 20 [--count 1] [--json]
  python3 led_resistor.py --self-test
"""
from __future__ import annotations

import argparse
import json
import math

E24 = [1.0, 1.1, 1.2, 1.3, 1.5, 1.6, 1.8, 2.0, 2.2, 2.4, 2.7, 3.0, 3.3, 3.6,
       3.9, 4.3, 4.7, 5.1, 5.6, 6.2, 6.8, 7.5, 8.2, 9.1]
WATTS = [0.125, 0.25, 0.5, 1.0, 2.0, 3.0, 5.0, 10.0]


def e24_up(ohms: float) -> float:
    """Smallest E24 value >= ohms, so the LED never sees more than the target current."""
    exp = math.floor(math.log10(ohms))
    frac = ohms / 10 ** exp
    for v in E24:
        if v >= frac - 1e-9:
            return v * 10 ** exp
    return 10.0 ** (exp + 1)


def calc(supply: float, forward: float, current_ma: float, count: int) -> dict:
    if count < 1:
        raise ValueError("count must be >= 1")
    drop = forward * count
    if drop >= supply:
        raise ValueError(f"forward drop {drop}V >= supply {supply}V: LED string cannot conduct")
    head = supply - drop
    ideal = head / (current_ma / 1000.0)
    chosen = e24_up(ideal)
    actual_ma = head / chosen * 1000.0
    power = head * head / chosen
    rating = next(w for w in WATTS if w >= 2 * power)
    return {
        "supply_v": supply,
        "led_drop_v": round(drop, 3),
        "resistor_v": round(head, 3),
        "ideal_ohms": round(ideal, 2),
        "chosen_ohms": round(chosen, 4),
        "actual_ma": round(actual_ma, 2),
        "power_w": round(power, 4),
        "rating_w": rating,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--supply-v", type=float)
    ap.add_argument("--forward-v", type=float)
    ap.add_argument("--current-ma", type=float)
    ap.add_argument("--count", type=int, default=1, help="LEDs in series")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if a.self_test:
        r = calc(5, 2.0, 20, 1)
        assert r["ideal_ohms"] == 150.0 and r["chosen_ohms"] == 150.0, r
        assert r["actual_ma"] == 20.0 and r["power_w"] == 0.06, r
        assert r["rating_w"] == 0.125, r
        h = calc(12, 3.2, 350, 1)
        assert h["ideal_ohms"] == 25.14 and h["chosen_ohms"] == 27.0, h
        assert h["actual_ma"] == 325.93 and h["power_w"] == 2.8681 and h["rating_w"] == 10.0, h
        s = calc(12, 3.2, 20, 3)
        assert s["led_drop_v"] == 9.6 and s["ideal_ohms"] == 120.0, s
        try:
            calc(3.3, 3.5, 20, 1)
            raise AssertionError("expected ValueError")
        except ValueError:
            pass
        print("self-test ok")
        return 0

    missing = [k for k in ("supply_v", "forward_v", "current_ma") if getattr(a, k) is None]
    if missing:
        ap.error("missing required args: " + ", ".join(missing))
    r = calc(a.supply_v, a.forward_v, a.current_ma, a.count)
    if a.json:
        print(json.dumps(r, indent=2))
        return 0
    print("LED series resistor")
    print(f"supply            {r['supply_v']} V")
    print(f"LED drop          {r['led_drop_v']} V")
    print(f"across resistor   {r['resistor_v']} V")
    print(f"ideal resistor    {r['ideal_ohms']} ohm")
    print(f"E24 chosen        {r['chosen_ohms']} ohm")
    print(f"actual current    {r['actual_ma']} mA")
    print(f"resistor power    {r['power_w']} W")
    print(f"rating (2x)       {r['rating_w']} W")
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
