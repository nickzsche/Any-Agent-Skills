#!/usr/bin/env python3
"""Estimate disk needed for log retention from event rate and average line size.

Usage:
  python3 log_volume.py --events-per-sec 1200 --avg-line-bytes 320 --retention-days 30 \
      [--compress-ratio 6] [--json]
  python3 log_volume.py --self-test
"""
from __future__ import annotations

import argparse
import json

GIB = 1024 ** 3


def forecast(events_per_sec: float, line_bytes: float, days: int, compress: float = 1.0) -> dict:
    if events_per_sec < 0 or line_bytes < 0 or days <= 0:
        raise ValueError("rates must be >= 0 and retention-days must be > 0")
    if compress < 1:
        raise ValueError("compress-ratio must be >= 1 (output is smaller than input)")
    per_day_bytes = events_per_sec * line_bytes * 86400
    raw_total = per_day_bytes * days
    return {
        "bytes_per_day": per_day_bytes,
        "gib_per_day": round(per_day_bytes / GIB, 3),
        "raw_gib_total": round(raw_total / GIB, 2),
        "compressed_gib_total": round(raw_total / compress / GIB, 2),
        "gib_per_month": round(per_day_bytes * 30 / GIB, 2),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--events-per-sec", type=float)
    ap.add_argument("--avg-line-bytes", type=float)
    ap.add_argument("--retention-days", type=int)
    ap.add_argument("--compress-ratio", type=float, default=1.0, help="compressed size divides by this")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if a.self_test:
        r = forecast(1200, 320, 30, 6)
        assert r["gib_per_day"] == 30.899, r
        assert r["raw_gib_total"] == 926.97 and r["compressed_gib_total"] == 154.5, r
        assert r["gib_per_month"] == 926.97, r
        zero = forecast(0, 320, 30)
        assert zero["raw_gib_total"] == 0.0, zero
        try:
            forecast(1, 1, 30, 0.5)
            raise AssertionError("expected ValueError")
        except ValueError:
            pass
        print("self-test ok")
        return 0

    missing = [k for k in ("events_per_sec", "avg_line_bytes", "retention_days")
               if getattr(a, k) is None]
    if missing:
        ap.error("missing required args: " + ", ".join(missing))
    r = forecast(a.events_per_sec, a.avg_line_bytes, a.retention_days, a.compress_ratio)
    if a.json:
        print(json.dumps(r, indent=2))
        return 0
    print("Log volume forecast")
    print(f"per day           {r['gib_per_day']} GiB")
    print(f"per 30 days       {r['gib_per_month']} GiB")
    print(f"raw retention     {r['raw_gib_total']} GiB  ({a.retention_days} days)")
    if a.compress_ratio > 1:
        print(f"compressed        {r['compressed_gib_total']} GiB  (/{a.compress_ratio:g})")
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
