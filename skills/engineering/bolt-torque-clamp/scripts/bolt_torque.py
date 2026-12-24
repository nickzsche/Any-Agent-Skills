#!/usr/bin/env python3
"""Torque and clamp load for a metric steel bolt preloaded to a fraction of proof strength.

Usage:
  python3 bolt_torque.py --diameter-mm 10 --grade 8.8 [--preload-fraction 0.7] [--k 0.2] [--json]
  python3 bolt_torque.py --diameter-mm 10 --grade 8.8 --torque-nm 49
  python3 bolt_torque.py --self-test

With --torque-nm the script inverts the model instead: it reports the clamp load
and preload fraction that the given torque produces.
Exit 0 on success, 2 on invalid inputs.
"""
from __future__ import annotations

import argparse
import json
import sys

# coarse-thread pitch (mm) for common metric sizes
PITCH = {6: 1.0, 8: 1.25, 10: 1.5, 12: 1.75, 16: 2.0, 20: 2.5, 24: 3.0, 30: 3.5, 36: 4.0}
# proof strength (MPa)
PROOF = {"8.8": 600, "10.9": 830, "12.9": 970}
K_LOW, K_HIGH = 0.15, 0.25  # typical nut-factor scatter for as-received steel fasteners


def stress_area(d_mm: float, pitch: float) -> float:
    return 0.7854 * (d_mm - 0.9382 * pitch) ** 2  # mm^2, ISO 898 tensile stress area


def compute(d_mm: float, grade: str, fraction: float, k: float) -> dict:
    if d_mm not in PITCH:
        raise ValueError(f"diameter must be one of {sorted(PITCH)} mm")
    if grade not in PROOF:
        raise ValueError(f"grade must be one of {sorted(PROOF)}")
    if not 0 < fraction <= 1:
        raise ValueError("preload fraction must be in (0, 1]")
    if not 0.05 <= k <= 0.5:
        raise ValueError("nut factor k must be between 0.05 and 0.5")
    area = stress_area(d_mm, PITCH[d_mm])
    proof_load = PROOF[grade] * area / 1000  # kN
    preload = fraction * proof_load
    torque = lambda kk: kk * preload * 1000 * d_mm / 1000  # N*m
    return {
        "diameter_mm": d_mm, "grade": grade, "stress_area_mm2": round(area, 2),
        "proof_load_kn": round(proof_load, 2), "preload_kn": round(preload, 2),
        "preload_fraction": fraction, "k": k, "torque_nm": round(torque(k), 1),
        "torque_range_nm": [round(torque(K_LOW), 1), round(torque(K_HIGH), 1)],
    }


def from_torque(d_mm: float, grade: str, torque_nm: float, k: float) -> dict:
    if d_mm not in PITCH:
        raise ValueError(f"diameter must be one of {sorted(PITCH)} mm")
    if grade not in PROOF:
        raise ValueError(f"grade must be one of {sorted(PROOF)}")
    if torque_nm <= 0:
        raise ValueError("torque must be > 0")
    preload = torque_nm / (k * d_mm / 1000) / 1000  # kN
    proof_load = PROOF[grade] * stress_area(d_mm, PITCH[d_mm]) / 1000
    return compute(d_mm, grade, min(preload / proof_load, 1.0), k)


def render(r: dict) -> str:
    lo, hi = r["torque_range_nm"]
    return "\n".join([
        f"Bolt:            M{r['diameter_mm']:g} grade {r['grade']}",
        f"Tensile area:    {r['stress_area_mm2']:.1f} mm^2",
        f"Proof load:      {r['proof_load_kn']:.1f} kN",
        f"Preload:         {r['preload_kn']:.1f} kN ({r['preload_fraction']*100:.0f}% of proof, k={r['k']})",
        f"Torque:          {r['torque_nm']:.1f} N*m",
        f"Torque scatter:  {lo:.1f} - {hi:.1f} N*m for k in [0.15, 0.25]",
    ])


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    r = compute(10, "8.8", 0.7, 0.2)
    assert abs(r["stress_area_mm2"] - 58.0) < 0.1, r
    assert abs(r["preload_kn"] - 24.4) < 0.1, r
    assert abs(r["torque_nm"] - 48.7) < 0.2, r
    # round trip: the torque from compute() maps back to the same preload fraction
    rt = from_torque(10, "8.8", r["torque_nm"], 0.2)
    assert abs(rt["preload_kn"] - r["preload_kn"]) < 0.2, rt
    assert compute(12, "10.9", 0.7, 0.2)["torque_nm"] > r["torque_nm"]
    for bad in (lambda: compute(11, "8.8", 0.7, 0.2), lambda: compute(10, "5.6", 0.7, 0.2),
                lambda: compute(10, "8.8", 1.5, 0.2), lambda: from_torque(10, "8.8", -1, 0.2)):
        try:
            bad()
        except ValueError:
            pass
        else:
            raise AssertionError("expected ValueError")
    print("bolt_torque: self-test passed")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--diameter-mm", type=float)
    ap.add_argument("--grade", choices=sorted(PROOF))
    ap.add_argument("--preload-fraction", type=float, default=0.7)
    ap.add_argument("--k", type=float, default=0.2, help="nut factor (0.2 dry, ~0.15 lubricated)")
    ap.add_argument("--torque-nm", type=float, help="invert: what preload does this torque give?")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if a.diameter_mm is None or not a.grade:
        ap.error("--diameter-mm and --grade are required")
    try:
        r = from_torque(a.diameter_mm, a.grade, a.torque_nm, a.k) if a.torque_nm else compute(a.diameter_mm, a.grade, a.preload_fraction, a.k)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(json.dumps(r, indent=2) if a.json else render(r))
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
