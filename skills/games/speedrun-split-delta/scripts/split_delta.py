#!/usr/bin/env python3
"""Compare speedrun splits against a personal best, with medals and deltas.

CSV columns: split,pb,run (times as MM:SS.mmm or HH:MM:SS.mmm).
Usage:
  python3 split_delta.py splits.csv [--json]
  python3 split_delta.py --self-test
"""
from __future__ import annotations

import argparse
import csv
import json


def to_sec(t: str) -> float:
    parts = t.strip().split(":")
    if len(parts) == 1:
        return float(parts[0])
    if len(parts) == 2:
        return int(parts[0]) * 60 + float(parts[1])
    if len(parts) == 3:
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
    raise ValueError(f"bad time {t!r}")


def fmt(sec: float) -> str:
    sign = "-" if sec < 0 else "+"
    sec = abs(sec)
    m, s = divmod(sec, 60)
    return f"{sign}{int(m):02d}:{s:06.3f}"


def fmt_clock(sec: float) -> str:
    m, s = divmod(sec, 60)
    h, m = divmod(int(m), 60)
    if h:
        return f"{h}:{m:02d}:{s:06.3f}"
    return f"{int(m):02d}:{s:06.3f}"


def compare(rows: list[dict]) -> dict:
    cum_pb = cum_run = 0.0
    splits = []
    for r in rows:
        pb, run = to_sec(r["pb"]), to_sec(r["run"])
        cum_pb += pb
        cum_run += run
        delta = run - pb
        splits.append({
            "split": r["split"],
            "pb": fmt_clock(pb),
            "run": fmt_clock(run),
            "delta": round(delta, 3),
            "delta_text": fmt(delta),
            "medal": "gold" if delta < 0 else ("even" if delta == 0 else "lost"),
            "cumulative": round(cum_run - cum_pb, 3),
        })
    return {
        "splits": splits,
        "pb_total": fmt_clock(cum_pb),
        "run_total": fmt_clock(cum_run),
        "delta": round(cum_run - cum_pb, 3),
        "delta_text": fmt(cum_run - cum_pb),
        "golds": sum(1 for s in splits if s["medal"] == "gold"),
        "lost": sum(1 for s in splits if s["medal"] == "lost"),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("csv_path", nargs="?")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if a.self_test:
        rows = [
            {"split": "1", "pb": "00:30.000", "run": "00:28.500"},
            {"split": "2", "pb": "01:00.000", "run": "01:02.250"},
        ]
        res = compare(rows)
        assert res["splits"][0]["delta"] == -1.5 and res["splits"][0]["medal"] == "gold", res
        assert res["splits"][1]["delta_text"] == "+00:02.250", res["splits"][1]
        assert res["delta"] == 0.75 and res["golds"] == 1 and res["lost"] == 1, res
        assert res["pb_total"] == "01:30.000" and res["run_total"] == "01:30.750", res
        assert to_sec("1:02:03.500") == 3723.5
        assert fmt(-75.0) == "-01:15.000"
        print("self-test ok")
        return 0

    if not a.csv_path:
        ap.error("csv path is required")
    with open(a.csv_path, newline="", encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    res = compare(rows)
    if a.json:
        print(json.dumps(res, indent=2))
    else:
        print(f"Split comparison ({a.csv_path})")
        print(f"{'split':<14}{'pb':>12}{'run':>12}{'delta':>12}  medal")
        for s in res["splits"]:
            print(f"{s['split']:<14}{s['pb']:>12}{s['run']:>12}{s['delta_text']:>12}  {s['medal']}")
        print(f"total          {res['pb_total']:>12}{res['run_total']:>12}{res['delta_text']:>12}")
        print(f"golds {res['golds']}, lost {res['lost']}")
    return 0 if res["delta"] <= 0 else 1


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
