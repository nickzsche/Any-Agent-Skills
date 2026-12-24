#!/usr/bin/env python3
"""Find the best-fitting period for a timestamped event log (seasonality guess).

Usage: python3 period_finder.py events.csv --col ts [--min-period 1] [--max-period 168] [--json]

The CSV must have a timestamp column (ISO-8601) per event. Events are binned
into hourly counts and a range of candidate periods (in hours) is scored with
autocorrelation at lag = period. Use to answer "is this traffic daily or
weekly?" before choosing a forecasting model. Does not detect multiple
overlapping periods or sub-hourly seasonality.

ponytail: candidates longer than half the series are skipped; a 10-day log
cannot say anything about a 30-day cycle.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import math
import sys


def bin_hourly(events: list[dt.datetime]) -> list[float]:
    t0 = min(events)
    hours = [(t - t0).total_seconds() / 3600 for t in events]
    bins = [0.0] * (int(max(hours)) + 1)
    for h in hours:
        bins[int(h)] += 1
    return bins


def autocorr_at_lag(series: list[float], lag: int) -> float:
    n = len(series)
    if lag <= 0 or lag >= n // 2:
        raise ValueError("lag must be between 1 and half the series length")
    x, y = series[:-lag], series[lag:]
    mx, my = sum(x) / len(x), sum(y) / len(y)
    num = sum((a - mx) * (b - my) for a, b in zip(x, y))
    den = math.sqrt(sum((a - mx) ** 2 for a in x) * sum((b - my) ** 2 for b in y))
    return num / den if den else 0.0


def best_period(events: list[dt.datetime], min_p: int, max_p: int) -> dict:
    if not events:
        raise ValueError("no events")
    bins = bin_hourly(events)
    scores = {p: autocorr_at_lag(bins, p) for p in range(min_p, min(max_p, len(bins) // 2 - 1) + 1)}
    if not scores:
        raise ValueError("series too short for requested period range")
    # A daily pattern also correlates perfectly at 48, 72, ... h; report the
    # smallest period whose score is within 0.02 of the maximum.
    top = max(scores.values())
    best = min(p for p, s in scores.items() if s >= top - 0.02)
    return {"best_period_h": best, "autocorr": scores[best], "hours_of_data": len(bins), "scores": scores}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--col", default="ts")
    ap.add_argument("--min-period", type=int, default=1)
    ap.add_argument("--max-period", type=int, default=168)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    with open(a.csv, newline="", encoding="utf-8-sig") as f:
        ts = [dt.datetime.fromisoformat(r[a.col]) for r in csv.DictReader(f) if r.get(a.col)]
    if not ts:
        raise SystemExit(f"no parseable timestamps in column '{a.col}'")
    r = best_period(ts, a.min_period, a.max_period)
    if a.json:
        print(json.dumps({k: v for k, v in r.items() if k != "scores"}, indent=2))
        return 0
    print(f"Events binned        {len(ts)} events over {r['hours_of_data']} h")
    print(f"Best period          {r['best_period_h']} h (autocorr {r['autocorr']:+.2f})")
    print("Top 3 candidates")
    for p, s in sorted(r["scores"].items(), key=lambda kv: -kv[1])[:3]:
        print(f"  {p:>4} h   autocorr {s:+.3f}")
    return 0


def _self_test() -> None:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    import random

    base = dt.datetime(2026, 1, 1)
    daily = [base + dt.timedelta(hours=24 * i, minutes=i % 3) for i in range(30)]
    assert best_period(daily, 1, 168)["best_period_h"] == 24, "pure daily must report 24, not 48"
    weekly = [base + dt.timedelta(hours=168 * i, minutes=5 * i) for i in range(12)]
    assert best_period(weekly, 1, 168)["best_period_h"] == 168, "weekly must report 168"
    rnd = random.Random(1)
    noise = sorted(base + dt.timedelta(hours=rnd.randrange(0, 24 * 60)) for _ in range(200))
    assert best_period(noise, 1, 168)["autocorr"] < 0.6, "noise must not show a strong lag"
    try:
        best_period([base], 1, 168)
    except ValueError:
        pass
    else:
        raise AssertionError("too short must raise")
    print("period_finder self-test ok")


def _file_error(e: OSError, out=None) -> int:
    """One line `error: <file>: <reason>`; return exit code 2."""
    import sys
    print(f"error: {getattr(e, 'filename', None) or e}: {e.strerror or e}",
          file=out if out is not None else sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        if "--self-test" in sys.argv:
            _self_test()
        else:
            raise SystemExit(main())
    except OSError as e:
        raise SystemExit(_file_error(e))
