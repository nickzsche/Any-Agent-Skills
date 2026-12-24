#!/usr/bin/env python3
"""Rough PV array sizing from daily energy demand and peak sun hours.

Usage:
  python3 pv_sizing.py --daily-kwh 10 --peak-sun-hours 4.5
  python3 pv_sizing.py --daily-kwh 10 --peak-sun-hours 4.5 --panel-watts 400 --json
  python3 pv_sizing.py --self-test
"""
from __future__ import annotations

import argparse
import json
import math
import sys


def size(daily_kwh: float, peak_sun_hours: float, derate: float = 0.78,
         panel_watts: float = 400, dc_ac_ratio: float = 1.2) -> dict:
    if daily_kwh <= 0 or peak_sun_hours <= 0 or panel_watts <= 0:
        raise ValueError("daily energy, sun hours and panel watts must be positive")
    if not 0 < derate <= 1:
        raise ValueError("derate must be in (0, 1]")
    required_kw = daily_kwh / (peak_sun_hours * derate)
    panels = math.ceil(required_kw * 1000 / panel_watts)
    array_kw = panels * panel_watts / 1000
    daily_est = array_kw * peak_sun_hours * derate
    annual_kwh = daily_est * 365
    inverter_kw = array_kw / dc_ac_ratio
    return {
        "required_kw": round(required_kw, 2),
        "panel_count": panels,
        "panel_watts": panel_watts,
        "array_kw": round(array_kw, 2),
        "daily_kwh_est": round(daily_est, 2),
        "annual_kwh_est": round(annual_kwh),
        "inverter_kw": round(inverter_kw, 2),
        "dc_ac_ratio": dc_ac_ratio,
    }


def render(r: dict, daily_kwh: float, peak_sun_hours: float, derate: float) -> str:
    return "\n".join([
        "PV array sizing",
        f"daily load          {daily_kwh:g} kWh/day",
        f"peak sun hours      {peak_sun_hours:g} h/day",
        f"system derate       {derate * 100:g}%",
        f"required array      {r['required_kw']:.2f} kW DC",
        f"panel count         {r['panel_count']} x {r['panel_watts']:g} W "
        f"= {r['array_kw']:.2f} kW DC",
        f"estimated output    {r['daily_kwh_est']:.2f} kWh/day, "
        f"{r['annual_kwh_est']:,} kWh/year",
        f"suggested inverter  {r['inverter_kw']:.2f} kW AC "
        f"(DC/AC {r['dc_ac_ratio']:g})",
    ])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--daily-kwh", type=float, required=False, default=10.0)
    ap.add_argument("--peak-sun-hours", type=float, default=4.5)
    ap.add_argument("--derate", type=float, default=0.78,
                    help="combined system derate (default 0.78)")
    ap.add_argument("--panel-watts", type=float, default=400)
    ap.add_argument("--dc-ac-ratio", type=float, default=1.2)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if args.self_test:
        r = size(10, 4.5, 0.78, 400, 1.2)
        assert r["required_kw"] == 2.85, r
        assert r["panel_count"] == 8 and r["array_kw"] == 3.2, r
        assert r["daily_kwh_est"] == 11.23 and r["annual_kwh_est"] == 4100, r
        assert r["inverter_kw"] == 2.67, r
        assert size(4, 5, 0.8, 500)["panel_count"] == 2
        try:
            size(0, 4)
        except ValueError:
            pass
        else:  # pragma: no cover
            raise AssertionError("zero load must fail")
        print("self-test ok")
        return 0

    try:
        r = size(args.daily_kwh, args.peak_sun_hours, args.derate,
                 args.panel_watts, args.dc_ac_ratio)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(r, indent=2))
    else:
        print(render(r, args.daily_kwh, args.peak_sun_hours, args.derate))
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
