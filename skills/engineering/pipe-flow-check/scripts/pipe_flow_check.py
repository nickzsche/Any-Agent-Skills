#!/usr/bin/env python3
"""Pipe flow check: velocity, Reynolds number, Darcy friction factor and head loss.

Usage:
  python3 pipe_flow_check.py --diameter 50 --flow 10 --length 30
  python3 pipe_flow_check.py --diameter 50 --flow 10 --length 30 --roughness 0.045 --viscosity 1.0
  python3 pipe_flow_check.py --self-test

Units: diameter mm, flow m^3/h, length m, roughness mm, viscosity cSt (mm^2/s).
Uses Darcy-Weisbach + Swamee-Jain friction factor. Exit 0 ok, 1 when velocity or
head loss exceeds the given limits, 2 on invalid input.
"""
from __future__ import annotations

import argparse
import math
import sys

G = 9.80665


def compute(diameter_mm: float, flow_m3h: float, length_m: float,
            roughness_mm: float = 0.045, viscosity_cst: float = 1.0,
            max_velocity: float = 2.5, max_head_loss: float | None = None) -> dict:
    if diameter_mm <= 0 or flow_m3h <= 0 or length_m <= 0:
        raise ValueError("diameter, flow and length must be positive")
    if roughness_mm < 0 or viscosity_cst <= 0:
        raise ValueError("roughness >= 0 and viscosity > 0 required")
    d = diameter_mm / 1000
    q = flow_m3h / 3600
    area = math.pi * d * d / 4
    velocity = q / area
    nu = viscosity_cst * 1e-6
    reynolds = velocity * d / nu
    rel_rough = roughness_mm / diameter_mm
    if reynolds < 2000:
        regime = "laminar"
        friction = 64 / reynolds
    else:
        regime = "transitional" if reynolds < 4000 else "turbulent"
        friction = 0.25 / (math.log10(rel_rough / 3.7 + 5.74 / reynolds ** 0.9)) ** 2
    head_loss = friction * (length_m / d) * velocity ** 2 / (2 * G)
    issues = []
    if velocity > max_velocity:
        issues.append(f"velocity {velocity:.2f} m/s > {max_velocity:g} m/s")
    if velocity < 0.3:
        issues.append(f"velocity {velocity:.2f} m/s < 0.3 m/s (sediment risk)")
    if max_head_loss is not None and head_loss > max_head_loss:
        issues.append(f"head loss {head_loss:.2f} m > {max_head_loss:g} m")
    return {"diameter_mm": diameter_mm, "flow_m3h": flow_m3h, "velocity": velocity,
            "reynolds": reynolds, "regime": regime, "friction": friction,
            "head_loss": head_loss, "length_m": length_m, "issues": issues,
            "ok": not issues}


def render(res: dict) -> str:
    verdict = "PASS" if res["ok"] else "FAIL"
    lines = [
        f"Velocity: {res['velocity']:.2f} m/s  (D={res['diameter_mm']:g} mm, Q={res['flow_m3h']:g} m3/h)",
        f"Reynolds: {res['reynolds']:,.0f} ({res['regime']})",
        f"Friction factor f: {res['friction']:.4f}",
        f"Head loss: {res['head_loss']:.2f} m over {res['length_m']:g} m  -> {verdict}",
    ]
    if res["issues"]:
        lines.append("Issues: " + "; ".join(res["issues"]))
    return "\n".join(lines)


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    res = compute(50, 10, 30)
    area = math.pi * 0.05 ** 2 / 4
    v = (10 / 3600) / area
    assert abs(res["velocity"] - v) < 1e-9
    assert abs(v - 1.4147) < 1e-3
    assert abs(res["reynolds"] - v * 0.05 / 1e-6) < 1e-3
    assert res["regime"] == "turbulent"
    # Swamee-Jain for eps/D = 0.0009, Re ~ 70.7k
    f_exp = 0.25 / (math.log10(0.0009 / 3.7 + 5.74 / res["reynolds"] ** 0.9)) ** 2
    assert abs(res["friction"] - f_exp) < 1e-12
    assert abs(res["head_loss"] - f_exp * (30 / 0.05) * v * v / (2 * G)) < 1e-9
    assert res["ok"] and res["issues"] == []
    # Laminar: f = 64/Re
    lam = compute(10, 0.05, 1)
    assert lam["regime"] == "laminar" and abs(lam["friction"] - 64 / lam["reynolds"]) < 1e-12
    # Velocity limits
    fast = compute(50, 60, 10)
    assert fast["velocity"] > 2.5 and not fast["ok"]
    assert any("velocity" in i for i in fast["issues"])
    slow = compute(200, 5, 10)
    assert any("< 0.3" in i for i in slow["issues"])
    # Head loss limit
    limited = compute(50, 10, 30, max_head_loss=0.1)
    assert not limited["ok"] and any("head loss" in i for i in limited["issues"])
    assert "PASS" in render(res) and "FAIL" in render(fast)
    for bad in [(0, 10, 5), (50, 0, 5), (50, 10, -1), (50, 10, 5, -1), (50, 10, 5, 0.045, 0)]:
        try:
            compute(*bad)
            raise AssertionError(f"should raise: {bad}")
        except ValueError:
            pass
    print("self-test ok")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--diameter", type=float, help="internal diameter in mm")
    ap.add_argument("--flow", type=float, help="flow rate in m3/h")
    ap.add_argument("--length", type=float, help="pipe length in m")
    ap.add_argument("--roughness", type=float, default=0.045, help="absolute roughness mm (default 0.045 steel)")
    ap.add_argument("--viscosity", type=float, default=1.0, help="kinematic viscosity cSt (default 1.0 water 20C)")
    ap.add_argument("--max-velocity", type=float, default=2.5)
    ap.add_argument("--max-head-loss", type=float, default=None)
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        self_test()
        return 0
    missing = [n for n, v in (("--diameter", args.diameter), ("--flow", args.flow),
                              ("--length", args.length)) if v is None]
    if missing:
        ap.error("required: " + ", ".join(missing))
    try:
        res = compute(args.diameter, args.flow, args.length, args.roughness,
                      args.viscosity, args.max_velocity, args.max_head_loss)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(render(res))
    return 0 if res["ok"] else 1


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
