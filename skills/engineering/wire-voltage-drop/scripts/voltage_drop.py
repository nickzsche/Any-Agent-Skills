#!/usr/bin/env python3
"""Voltage drop check for AWG copper/aluminum wire runs.

Usage:
  python3 voltage_drop.py --amps 15 --length-ft 100 --awg 14 --voltage 120 --system 1ph
  python3 voltage_drop.py --amps 30 --length-ft 200 --awg 8 --voltage 480 --system 3ph
  python3 voltage_drop.py --self-test
Exit 1 when the drop exceeds --max-drop percent (default 3.0).
"""
from __future__ import annotations

import argparse
import math
import sys

# Ohms per 1000 ft at 75 C (uncoated). Negative keys: 0 = 1/0, -1 = 2/0, -2 = 3/0, -3 = 4/0.
COPPER = {14: 3.07, 12: 1.93, 10: 1.21, 8: 0.764, 6: 0.491, 4: 0.308, 3: 0.245,
          2: 0.194, 1: 0.154, 0: 0.122, -1: 0.0967, -2: 0.0766, -3: 0.0608}
ALUMINUM = {12: 3.15, 10: 1.99, 8: 1.26, 6: 0.808, 4: 0.508, 2: 0.319, 1: 0.254,
            0: 0.201, -1: 0.159, -2: 0.126, -3: 0.100}
MULT = {"dc": 2.0, "1ph": 2.0, "3ph": math.sqrt(3)}


def parse_awg(raw: str) -> int:
    s = raw.strip().upper()
    if s.endswith("/0"):
        return 1 - int(s[:-2])
    return int(s)


def awg_label(k: int) -> str:
    return f"{1 - k}/0" if k <= 0 else str(k)


def calc(amps: float, length_ft: float, awg: int, voltage: float, system: str,
         material: str = "copper", max_drop: float = 3.0) -> dict:
    table = COPPER if material == "copper" else ALUMINUM
    if awg not in table:
        raise ValueError(f"AWG {awg_label(awg)} not in {material} table "
                         f"(supported: {', '.join(awg_label(k) for k in sorted(table, reverse=True))})")
    r = table[awg] / 1000.0
    mult = MULT[system]
    drop = amps * r * length_ft * mult
    pct = drop / voltage * 100.0
    return {"drop_v": drop, "pct": pct, "pass": pct <= max_drop, "r_per_kft": table[awg],
            "mult": mult, "length_ft": length_ft, "voltage": voltage, "max_drop": max_drop}


def selftest() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    assert parse_awg("1/0") == 0 and parse_awg("4/0") == -3 and parse_awg("14") == 14
    r1 = calc(15, 100, 14, 120, "1ph")
    assert abs(r1["drop_v"] - 9.21) < 1e-6 and not r1["pass"], r1
    r2 = calc(20, 50, 12, 240, "1ph")
    assert abs(r2["drop_v"] - 3.86) < 1e-6 and r2["pass"], r2
    r3 = calc(30, 200, 8, 480, "3ph")
    assert abs(r3["drop_v"] - 30 * 0.764 / 1000 * 200 * math.sqrt(3)) < 1e-6, r3
    r4 = calc(10, 100, 2, 240, "dc", material="aluminum")
    assert abs(r4["drop_v"] - 10 * 0.319 / 1000 * 100 * 2) < 1e-6, r4
    try:
        calc(10, 10, 99, 120, "dc")
    except ValueError:
        pass
    else:
        raise AssertionError("unsupported AWG accepted")
    print("self-test ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--amps", type=float)
    ap.add_argument("--length-ft", type=float)
    ap.add_argument("--awg")
    ap.add_argument("--voltage", type=float)
    ap.add_argument("--system", default="1ph", choices=["dc", "1ph", "3ph"])
    ap.add_argument("--material", default="copper", choices=["copper", "aluminum"])
    ap.add_argument("--max-drop", type=float, default=3.0)
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return selftest()
    if None in (a.amps, a.length_ft, a.awg, a.voltage):
        ap.error("--amps, --length-ft, --awg and --voltage are required")
    res = calc(a.amps, a.length_ft, parse_awg(a.awg), a.voltage, a.system, a.material, a.max_drop)
    print(f"wire             {awg_label(parse_awg(a.awg))} AWG {a.material}")
    print(f"run              {res['length_ft']:g} ft, {a.system} (x{res['mult']:.3f})")
    print(f"resistance       {res['r_per_kft']} ohm/1000 ft")
    print(f"voltage drop     {res['drop_v']:.2f} V ({res['pct']:.2f}%)")
    print(f"limit            {a.max_drop:g}%")
    print("result           PASS" if res["pass"] else "result           FAIL")
    return 0 if res["pass"] else 1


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
