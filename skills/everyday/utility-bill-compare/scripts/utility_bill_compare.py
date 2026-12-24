#!/usr/bin/env python3
"""Compare utility bills period over period: usage/day, unit price, change flags.

Usage:
  python3 utility_bill_compare.py bills.csv [--threshold 20]
  python3 utility_bill_compare.py --self-test

CSV columns: period_start, period_end, usage, cost (unit optional, e.g. kWh).
Exit 0 on success, 2 on invalid input.
"""
from __future__ import annotations

import argparse
import csv
import sys
from datetime import date


def parse_date(s: str) -> date:
    return date.fromisoformat(s.strip())


def analyze(rows: list[dict[str, str]], threshold_pct: float = 20.0) -> list[dict]:
    out = []
    for i, r in enumerate(rows, 2):
        try:
            start, end = parse_date(r["period_start"]), parse_date(r["period_end"])
            usage, cost = float(r["usage"]), float(r["cost"])
        except (KeyError, ValueError) as exc:
            raise ValueError(f"row {i}: {exc}") from exc
        days = (end - start).days + 1
        if days <= 0:
            raise ValueError(f"row {i}: period_end before period_start")
        if usage < 0 or cost < 0:
            raise ValueError(f"row {i}: negative usage or cost")
        out.append({
            "start": start, "end": end, "days": days, "usage": usage, "cost": cost,
            "usage_per_day": usage / days,
            "unit_price": cost / usage if usage else 0.0,
        })
    out.sort(key=lambda x: x["start"])
    for idx, cur in enumerate(out):
        if idx == 0:
            cur["usage_change"] = None
            cur["cost_change"] = None
            cur["flag"] = ""
            continue
        prev = out[idx - 1]
        # Compare like-for-like daily usage, not raw period totals
        base_upd = prev["usage_per_day"]
        cur["usage_change"] = ((cur["usage_per_day"] - base_upd) / base_upd * 100) if base_upd else 0.0
        cur["cost_change"] = ((cur["cost"] - prev["cost"]) / prev["cost"] * 100) if prev["cost"] else 0.0
        flags = []
        if abs(cur["usage_change"]) >= threshold_pct:
            flags.append("usage")
        if abs(cur["cost_change"]) >= threshold_pct:
            flags.append("cost")
        cur["flag"] = "+".join(flags)
    return out


def render(periods: list[dict], threshold_pct: float) -> str:
    if not periods:
        return "no billing periods found"
    lines = [f"{'period':<24} {'days':>4} {'usage':>8} {'usage/day':>9} {'cost':>10} {'unit':>8}  change"]
    for p in periods:
        rng = f"{p['start'].isoformat()}..{p['end'].isoformat()}"
        if p["usage_change"] is None:
            change = "baseline"
        else:
            change = f"usage {p['usage_change']:+.1f}%  cost {p['cost_change']:+.1f}%"
            if p["flag"]:
                change += f"  FLAG({p['flag']})"
        lines.append(
            f"{rng:<24} {p['days']:>4} {p['usage']:>8.1f} {p['usage_per_day']:>9.2f} "
            f"{p['cost']:>10.2f} {p['unit_price']:>8.4f}  {change}"
        )
    flagged = sum(1 for p in periods if p["flag"])
    lines.append(f"{len(periods)} period(s), {flagged} over the {threshold_pct:g}% threshold")
    return "\n".join(lines)


SAMPLE_ROWS = [
    {"period_start": "2026-01-01", "period_end": "2026-01-31", "usage": "310", "cost": "1240"},
    {"period_start": "2026-02-01", "period_end": "2026-02-28", "usage": "280", "cost": "1150"},
    {"period_start": "2026-03-01", "period_end": "2026-03-31", "usage": "405", "cost": "1710"},
]


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    res = analyze(SAMPLE_ROWS, 20)
    jan, feb, mar = res
    assert jan["days"] == 31 and abs(jan["usage_per_day"] - 10.0) < 1e-9
    assert jan["usage_change"] is None and jan["flag"] == ""
    assert feb["days"] == 28 and abs(feb["usage_per_day"] - 10.0) < 1e-9
    # Raw usage fell 9.7% but daily usage is flat -> no usage flag
    assert abs(feb["usage_change"]) < 1e-9
    assert "usage" not in feb["flag"]
    assert mar["days"] == 31 and abs(mar["usage_per_day"] - 405 / 31) < 1e-9
    assert abs(mar["usage_change"] - ((405 / 31 - 10) / 10) * 100) < 1e-9
    assert mar["flag"] == "usage+cost"
    assert abs(mar["unit_price"] - 1710 / 405) < 1e-9
    out = render(res, 20)
    assert "baseline" in out and "FLAG(usage+cost)" in out and "3 period(s), 1 over" in out
    assert render([], 20) == "no billing periods found"
    # Threshold 50 suppresses the 30.6% usage jump? cost also 48.7% -> only usage below
    assert analyze(SAMPLE_ROWS, 50)[2]["flag"] == ""
    try:
        analyze([{"period_start": "2026-01-01", "period_end": "2025-12-01", "usage": "1", "cost": "1"}])
        raise AssertionError("reversed period should raise")
    except ValueError:
        pass
    try:
        analyze([{"period_start": "2026-01-01", "period_end": "2026-01-02", "usage": "x", "cost": "1"}])
        raise AssertionError("bad usage should raise")
    except ValueError:
        pass
    print("self-test ok")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("path", nargs="?")
    ap.add_argument("--threshold", type=float, default=20.0, help="percent change to flag")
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
        periods = analyze(rows, args.threshold)
    except (OSError, ValueError, csv.Error) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(render(periods, args.threshold))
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
