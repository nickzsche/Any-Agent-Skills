#!/usr/bin/env python3
"""Normalize weighted rubric scores from a CSV.

CSV columns: criterion,weight,max_points,score (header row required).
Usage:
  python3 rubric_score.py scores.csv [--bands "90:A,80:B,70:C,60:D"]
  python3 rubric_score.py --self-test
Exit 1 on malformed input (bad numbers, missing columns, max_points <= 0).
"""
from __future__ import annotations

import argparse
import csv
import io
import sys
from pathlib import Path

DEFAULT_BANDS = "90:A,80:B,70:C,60:D"


def parse_bands(spec: str) -> list[tuple[float, str]]:
    bands = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        thresh, _, grade = part.partition(":")
        bands.append((float(thresh), grade.strip()))
    return sorted(bands, reverse=True)


def grade_for(pct: float, bands: list[tuple[float, str]]) -> str:
    for thresh, grade in bands:
        if pct >= thresh:
            return grade
    return "F"


def score_csv(text: str) -> dict:
    rows = list(csv.DictReader(io.StringIO(text.strip())))
    if not rows:
        raise ValueError("no rows")
    need = {"criterion", "weight", "max_points", "score"}
    if not need.issubset(rows[0].keys()):
        raise ValueError(f"missing columns: {sorted(need - set(rows[0].keys()))}")
    out = []
    weight_sum = 0.0
    for i, r in enumerate(rows, start=2):
        try:
            w = float(r["weight"])
            mx = float(r["max_points"])
            sc = float(r["score"])
        except (TypeError, ValueError) as e:
            raise ValueError(f"row {i}: non-numeric value") from e
        if mx <= 0:
            raise ValueError(f"row {i}: max_points must be > 0")
        if sc < 0 or sc > mx:
            raise ValueError(f"row {i}: score {sc:g} outside 0..{mx:g}")
        weight_sum += w
        pct = sc / mx * 100.0
        out.append({"criterion": r["criterion"].strip(), "weight": w, "max": mx,
                    "score": sc, "pct": pct, "weighted": pct * w})
    if weight_sum <= 0:
        raise ValueError("weights sum to zero")
    for o in out:
        o["share"] = o["weight"] / weight_sum * 100.0
    total = sum(o["weighted"] for o in out) / weight_sum
    return {"rows": out, "total": total}


def selftest() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    text = ("criterion,weight,max_points,score\n"
            "accuracy,40,10,8\n"
            "clarity,30,10,9\n"
            "speed,30,10,6\n")
    res = score_csv(text)
    expected = (80 * 40 + 90 * 30 + 60 * 30) / 100.0
    assert abs(res["total"] - expected) < 1e-9, res["total"]  # 77.0
    bands = parse_bands(DEFAULT_BANDS)
    assert grade_for(res["total"], bands) == "C"
    assert grade_for(95, bands) == "A" and grade_for(45, bands) == "F"
    assert grade_for(90, bands) == "A" and grade_for(89.99, bands) == "B"
    res2 = score_csv("criterion,weight,max_points,score\na,1,10,10\nb,1,10,0\n")
    assert abs(res2["total"] - 50.0) < 1e-9
    for bad in ("criterion,weight,max_points,score\na,1,0,0\n",
                "criterion,weight,max_points,score\na,1,10,11\n",
                "criterion,weight,max_points,score\na,1,10,x\n",
                "name,weight\n"):
        try:
            score_csv(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"accepted bad input: {bad!r}")
    print("self-test ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Normalize weighted rubric scores from a CSV.")
    ap.add_argument("path", nargs="?")
    ap.add_argument("--bands", default=DEFAULT_BANDS)
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return selftest()
    if not a.path:
        ap.error("scores csv required")
    try:
        res = score_csv(Path(a.path).read_text(encoding="utf-8"))
        bands = parse_bands(a.bands)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(f"{'criterion':<18} {'weight':>6} {'score':>7} {'pct':>7} {'weighted':>9}")
    for o in res["rows"]:
        print(f"{o['criterion'][:18]:<18} {o['share']:>5.1f}% {o['score']:>3g}/{o['max']:<3g} "
              f"{o['pct']:>6.1f}% {o['weighted']:>9.1f}")
    print(f"\ntotal            {res['total']:.1f}/100  grade {grade_for(res['total'], bands)}")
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
