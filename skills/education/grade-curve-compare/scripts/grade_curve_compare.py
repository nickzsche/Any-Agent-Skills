#!/usr/bin/env python3
"""Compare grade distributions under raw, linear, sqrt and z-score curves.

Usage:
  python3 grade_curve_compare.py scores.csv [--max 100]
  python3 grade_curve_compare.py --self-test

CSV columns: student, score. Exit 0 on success, 2 on invalid input.
"""
from __future__ import annotations

import argparse
import csv
import math
import statistics
import sys

LETTERS = [("A", 90), ("B", 80), ("C", 70), ("D", 60), ("F", 0)]


def letter(score: float) -> str:
    for name, cutoff in LETTERS:
        if score >= cutoff:
            return name
    return "F"


def summarize(scores: list[float]) -> dict:
    if not scores:
        return {"n": 0, "mean": 0.0, "median": 0.0, "stdev": 0.0,
                "min": 0.0, "max": 0.0, "letters": {l: 0 for l, _ in LETTERS}}
    letters = {l: 0 for l, _ in LETTERS}
    for s in scores:
        letters[letter(s)] += 1
    return {"n": len(scores), "mean": statistics.fmean(scores),
            "median": statistics.median(scores),
            "stdev": statistics.pstdev(scores) if len(scores) > 1 else 0.0,
            "min": min(scores), "max": max(scores), "letters": letters}


def curve_none(raw: list[float], cap: float) -> list[float]:
    return [s / cap * 100 for s in raw]


def curve_linear(raw: list[float], cap: float) -> list[float]:
    pct = curve_none(raw, cap)
    if not pct:
        return []
    top = max(pct)
    if top <= 0:
        return pct
    shift = 100 - top
    return [min(100.0, p + shift) for p in pct]


def curve_sqrt(raw: list[float], cap: float) -> list[float]:
    return [100 * math.sqrt(max(0.0, s) / cap) for s in raw]


def curve_zscore(raw: list[float], cap: float) -> list[float]:
    pct = curve_none(raw, cap)
    if len(pct) < 2:
        return pct
    mu = statistics.fmean(pct)
    sd = statistics.pstdev(pct)
    if sd == 0:
        return [50.0 for _ in pct]
    return [min(100.0, max(0.0, 50 + 10 * (p - mu) / sd)) for p in pct]


CURVES = {"raw": curve_none, "linear": curve_linear, "sqrt": curve_sqrt, "zscore": curve_zscore}


def compare(rows: list[dict[str, str]], cap: float = 100.0) -> dict:
    if cap <= 0:
        raise ValueError("cap must be positive")
    try:
        raw = [float(r["score"]) for r in rows]
    except (KeyError, ValueError) as exc:
        raise ValueError(f"bad score row: {exc}") from exc
    if any(s < 0 or s > cap for s in raw):
        raise ValueError(f"scores must be between 0 and {cap:g}")
    out = {}
    for name, fn in CURVES.items():
        curved = fn(raw, cap)
        out[name] = {"scores": curved, "summary": summarize(curved)}
    return out


def render(res: dict) -> str:
    header = f"{'curve':<8} {'mean':>6} {'median':>6} {'sd':>5}  {'min':>5} {'max':>5}  A   B   C   D   F"
    lines = [header]
    for name in ("raw", "linear", "sqrt", "zscore"):
        s = res[name]["summary"]
        lt = s["letters"]
        lines.append(
            f"{name:<8} {s['mean']:>6.1f} {s['median']:>6.1f} {s['stdev']:>5.1f}  "
            f"{s['min']:>5.1f} {s['max']:>5.1f}  "
            f"{lt['A']:>2}  {lt['B']:>2}  {lt['C']:>2}  {lt['D']:>2}  {lt['F']:>2}"
        )
    lines.append(f"{res['raw']['summary']['n']} students, percentage scale with letter cutoffs 90/80/70/60")
    return "\n".join(lines)


SAMPLE_ROWS = [
    {"student": "A", "score": "42"}, {"student": "B", "score": "55"},
    {"student": "C", "score": "61"}, {"student": "D", "score": "68"},
    {"student": "E", "score": "73"}, {"student": "F", "score": "81"},
    {"student": "G", "score": "88"}, {"student": "H", "score": "94"},
]


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    res = compare(SAMPLE_ROWS, 100)
    raw = res["raw"]["summary"]
    assert raw["n"] == 8 and abs(raw["mean"] - 70.25) < 1e-9
    assert abs(raw["stdev"] - statistics.pstdev([42, 55, 61, 68, 73, 81, 88, 94])) < 1e-9
    assert raw["letters"] == {"A": 1, "B": 2, "C": 1, "D": 2, "F": 2}
    lin = res["linear"]["summary"]
    assert abs(lin["max"] - 100.0) < 1e-9 and lin["letters"]["F"] == 1
    assert abs(lin["mean"] - (raw["mean"] + 6)) < 1e-9
    sq = res["sqrt"]["summary"]
    assert abs(sq["max"] - 100 * math.sqrt(0.94)) < 1e-9
    z = res["zscore"]["summary"]
    assert abs(z["mean"] - 50) < 1e-6 and abs(z["stdev"] - 10) < 1e-6
    # Cap scaling: /50 normalizes too
    half = compare([{"score": "25"}, {"score": "50"}], cap=50)
    assert abs(half["raw"]["summary"]["mean"] - 75) < 1e-9
    assert "curve" in render(res) and "8 students" in render(res)
    for bad_rows in ([{"score": "101"}], [{"score": "abc"}], [{"x": "1"}]):
        try:
            compare(bad_rows, 100)
            raise AssertionError(f"should raise: {bad_rows}")
        except ValueError:
            pass
    try:
        compare([], cap=0)
        raise AssertionError("zero cap should raise")
    except ValueError:
        pass
    flat = compare([{"score": "70"}, {"score": "70"}])
    assert flat["zscore"]["summary"]["mean"] == 50.0
    print("self-test ok")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("path", nargs="?")
    ap.add_argument("--max", dest="cap", type=float, default=100.0, help="max raw score")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        self_test()
        return 0
    if not args.path:
        ap.error("csv path required (or --self-test)")
    try:
        with open(args.path, newline="", encoding="utf-8-sig") as fh:
            rows = list(csv.DictReader(fh))
        res = compare(rows, args.cap)
    except (OSError, ValueError, csv.Error) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(render(res))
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
