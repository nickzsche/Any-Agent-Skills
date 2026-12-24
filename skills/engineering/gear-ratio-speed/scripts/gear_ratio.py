#!/usr/bin/env python3
"""Compound gear train ratio, output speed, and torque multiplier.

Usage:
  python3 gear_ratio.py --pairs 20:40,15:45 --rpm 1500 [--torque 2.0] [--json]
  python3 gear_ratio.py --self-test
"""
from __future__ import annotations

import argparse
import json


def train(pairs: list[tuple[float, float]], rpm: float, torque: float | None = None) -> dict:
    if not pairs:
        raise ValueError("at least one gear pair is required")
    ratio = 1.0
    out = []
    for driver, driven in pairs:
        if driver <= 0 or driven <= 0:
            raise ValueError("teeth counts must be positive")
        r = driven / driver
        ratio *= r
        out.append({"driver": driver, "driven": driven, "stage_ratio": round(r, 4)})
    res = {
        "stages": out,
        "overall_ratio": round(ratio, 4),
        "input_rpm": rpm,
        "output_rpm": round(rpm / ratio, 2),
        "speed_reduction": ratio >= 1,
        "torque_multiplier": round(ratio, 4),
    }
    if torque is not None:
        res["input_torque"] = torque
        res["output_torque"] = round(torque * ratio, 4)
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pairs", default="", help="comma list of driver:driven tooth counts, e.g. 20:40,15:45")
    ap.add_argument("--rpm", type=float, default=1000.0)
    ap.add_argument("--torque", type=float)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if a.self_test:
        r = train([(20, 40)], 1000)
        assert r["overall_ratio"] == 2.0 and r["output_rpm"] == 500.0, r
        r2 = train([(20, 40), (15, 45)], 1500)
        assert r2["overall_ratio"] == 6.0 and r2["output_rpm"] == 250.0, r2
        r3 = train([(40, 20)], 1000, 1.5)
        assert r3["output_rpm"] == 2000.0 and r3["output_torque"] == 0.75, r3
        assert r3["speed_reduction"] is False
        try:
            train([(0, 10)], 100)
            raise AssertionError("expected ValueError")
        except ValueError:
            pass
        print("self-test ok")
        return 0

    if not a.pairs:
        ap.error("--pairs is required")
    pairs = []
    for part in a.pairs.split(","):
        d, _, dr = part.partition(":")
        pairs.append((float(d), float(dr)))
    res = train(pairs, a.rpm, a.torque)
    if a.json:
        print(json.dumps(res, indent=2))
    else:
        print("Gear train")
        for i, s in enumerate(res["stages"], 1):
            print(f"stage {i}  {s['driver']:g}:{s['driven']:g}  ratio {s['stage_ratio']:g}")
        print(f"overall ratio       {res['overall_ratio']:g} : 1 ({'reduction' if res['speed_reduction'] else 'overdrive'})")
        print(f"input rpm           {res['input_rpm']:g}")
        print(f"output rpm          {res['output_rpm']:g}")
        print(f"torque multiplier   {res['torque_multiplier']:g}")
        if "output_torque" in res:
            print(f"output torque       {res['output_torque']:g} (from {res['input_torque']:g})")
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
