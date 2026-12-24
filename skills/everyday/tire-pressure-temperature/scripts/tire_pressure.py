#!/usr/bin/env python3
"""Adjust cold tire pressure for ambient temperature (rule of thumb: ~1 psi per 10 °F / ~1 kPa per 5 °C).

Usage: python3 tire_pressure.py --placard-psi 35 --placard-temp-c 20 --ambient-c -5
"""
from __future__ import annotations

import argparse
import json

# Ideal-gas constant-volume scaling: ΔP = P_abs · ΔT(K) / T(K). Measured tyre
# stiffness makes the effective slope ~half of ideal; use 1.8%/10°C ≈ 1 psi/10°F.
PSI_PER_10F = 1.0  # ponytail: rule-of-thumb slope, fits most passenger tyres ±0.3 psi
KPA_PER_PSI = 6.89476


def adjusted(placard_psi: float, placard_c: float, ambient_c: float) -> dict:
    if placard_psi <= 0:
        raise ValueError("placard pressure must be positive")
    delta_f = (ambient_c - placard_c) * 9 / 5
    delta_psi = delta_f / 10 * PSI_PER_10F
    psi = placard_psi + delta_psi
    return {
        "ambient_c": ambient_c,
        "delta_psi": delta_psi,
        "cold_set_psi": psi,
        "cold_set_kpa": psi * KPA_PER_PSI,
        "bar": psi * KPA_PER_PSI / 100,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--placard-psi", type=float, required=True)
    ap.add_argument("--placard-temp-c", type=float, default=20, help="temperature the placard pressure is specified at (default 20)")
    ap.add_argument("--ambient-c", type=float, required=True, help="current cold (overnight) ambient")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    try:
        r = adjusted(a.placard_psi, a.placard_temp_c, a.ambient_c)
    except ValueError as e:
        raise SystemExit(str(e))
    if a.json:
        print(json.dumps(r, indent=2))
        return 0
    print(f"Cold-fill target for {a.ambient_c:g} °C ambient")
    print(f"placard          {a.placard_psi:g} psi @ {a.placard_temp_c:g} °C")
    print(f"temperature Δ    {r['delta_psi']:+.1f} psi")
    print(f"set to           {r['cold_set_psi']:.1f} psi  ({r['cold_set_kpa']:.0f} kPa, {r['bar']:.2f} bar)")
    if a.ambient_c > 35 or a.ambient_c < -30:
        print("note: extreme ambient — re-check pressures after driving 10 minutes")
    return 0


def _self_test() -> None:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    r = adjusted(35, 20, -5)
    assert abs(r["delta_psi"] - -4.5) < 1e-9 and abs(r["cold_set_psi"] - 30.5) < 1e-9, r
    assert abs(adjusted(35, 20, 20)["cold_set_psi"] - 35) < 1e-9
    assert abs(adjusted(35, 20, 40)["cold_set_psi"] - 38.6) < 0.1
    try:
        adjusted(0, 20, 20)
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError")
    print("self-test ok")


def _file_error(e: OSError, out=None) -> int:
    """One line `error: <file>: <reason>`; return exit code 2."""
    import sys
    print(f"error: {getattr(e, 'filename', None) or e}: {e.strerror or e}",
          file=out if out is not None else sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        import sys

        if "--self-test" in sys.argv:
            _self_test()
        else:
            raise SystemExit(main())
    except OSError as e:
        raise SystemExit(_file_error(e))
