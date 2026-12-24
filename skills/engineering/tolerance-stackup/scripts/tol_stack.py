#!/usr/bin/env python3
"""Worst-case and RSS tolerance stack-up from a CSV dimension list.

Usage:
  python3 tol_stack.py stack.csv [--min LO] [--max HI] [--sigma 3] [--sim N] [--json]
  python3 tol_stack.py --self-test

CSV columns: name,nominal,tol   OR   name,nominal,plus,minus
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
import random
import sys
from pathlib import Path


def load_rows(text: str):
    rows = []
    reader = csv.DictReader(io.StringIO("\n".join(
        line for line in text.splitlines() if line.strip() and not line.lstrip().startswith("#")
    )))
    if reader.fieldnames is None:
        raise ValueError("empty CSV")
    fields = {f.strip().lower() for f in reader.fieldnames}
    if not {"name", "nominal"} <= fields:
        raise ValueError("CSV needs at least name,nominal")
    for i, raw in enumerate(reader, 1):
        row = {(k or "").strip().lower(): (v or "").strip() for k, v in raw.items()}
        try:
            nominal = float(row["nominal"])
            if "tol" in row and row["tol"]:
                tol = float(row["tol"])
                plus, minus = tol, tol
            else:
                plus = float(row.get("plus") or 0)
                minus = float(row.get("minus") or 0)
        except ValueError as exc:
            raise ValueError(f"row {i}: bad number ({exc})") from exc
        if plus < 0 or minus < 0:
            raise ValueError(f"row {i}: tolerances must be non-negative")
        rows.append({"name": row.get("name") or f"dim{i}", "nominal": nominal,
                     "plus": plus, "minus": minus})
    if not rows:
        raise ValueError("no rows")
    return rows


def analyze(rows, sigma: float = 3.0, sim: int = 0, seed: int = 12345):
    nominal = sum(r["nominal"] for r in rows)
    wc_plus = sum(r["plus"] for r in rows)
    wc_minus = sum(r["minus"] for r in rows)
    var = sum(max(r["plus"], r["minus"]) ** 2 for r in rows)
    rss = math.sqrt(var) * (sigma / 3.0)  # RSS at 3σ equals plain root-sum-square
    contributions = sorted(
        ((r["name"], (max(r["plus"], r["minus"]) ** 2) / var if var else 0.0) for r in rows),
        key=lambda x: -x[1],
    )
    out = {
        "nominal": nominal,
        "worst_case": (nominal - wc_minus, nominal + wc_plus),
        "rss": (nominal - rss, nominal + rss),
        "rss_halfwidth": rss,
        "sigma": sigma,
        "contributions": contributions,
    }
    if sim:
        rng = random.Random(seed)
        vals = []
        for _ in range(sim):
            total = 0.0
            for r in rows:
                half = (r["plus"] + r["minus"]) / 2
                centre = r["nominal"] + (r["plus"] - r["minus"]) / 2
                total += centre + rng.uniform(-half, half)
            vals.append(total)
        mean = sum(vals) / sim
        std = math.sqrt(sum((v - mean) ** 2 for v in vals) / (sim - 1))
        vals.sort()
        out["sim"] = {
            "n": sim,
            "mean": mean,
            "std": std,
            "min": vals[0],
            "max": vals[-1],
            "p0_135": vals[int(0.00135 * sim)],
            "p99_865": vals[int(0.99865 * sim) - 1],
        }
    return out


def verdict(lo, hi, lo_limit, hi_limit):
    if lo_limit is None and hi_limit is None:
        return "no spec given"
    ok = True
    msgs = []
    if lo_limit is not None and lo < lo_limit:
        ok = False
        msgs.append(f"low by {lo_limit - lo:.3f}")
    if hi_limit is not None and hi > hi_limit:
        ok = False
        msgs.append(f"high by {hi - hi_limit:.3f}")
    return "PASS" if ok else "FAIL (" + ", ".join(msgs) + ")"


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("csv", nargs="?")
    ap.add_argument("--min", dest="lo", type=float)
    ap.add_argument("--max", dest="hi", type=float)
    ap.add_argument("--sigma", type=float, default=3.0)
    ap.add_argument("--sim", type=int, default=0)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    if args.self_test:
        return self_test()
    if not args.csv:
        ap.error("give a CSV path")

    try:
        rows = load_rows(Path(args.csv).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    res = analyze(rows, args.sigma, args.sim)
    wc_lo, wc_hi = res["worst_case"]
    rss_lo, rss_hi = res["rss"]
    wc_verdict = verdict(wc_lo, wc_hi, args.lo, args.hi)
    rss_verdict = verdict(rss_lo, rss_hi, args.lo, args.hi)

    if args.json:
        print(json.dumps({**res, "verdict_worst_case": wc_verdict, "verdict_rss": rss_verdict},
                         indent=2, default=str))
        return 1 if wc_verdict.startswith("FAIL") and rss_verdict.startswith("FAIL") else 0

    print(f"{'part':<14} {'nominal':>9} {'tol':>12}  contrib%")
    for r in rows:
        share = next((c[1] for c in res["contributions"] if c[0] == r["name"]), 0.0)
        tol = f"±{r['plus']:g}" if r["plus"] == r["minus"] else f"+{r['plus']:g}/-{r['minus']:g}"
        print(f"{r['name']:<14} {r['nominal']:>9.3f} {tol:>12}  {share * 100:>6.1f}%")
    print("-" * 52)
    print(f"{'chain nominal':<14} {res['nominal']:.3f}   worst-case "
          f"{res['nominal']:.3f} +{wc_hi - res['nominal']:.3f}/-{res['nominal'] - wc_lo:.3f}"
          f"  -> {wc_lo:.3f} .. {wc_hi:.3f}")
    if args.lo is not None or args.hi is not None:
        print(f"spec           {args.lo if args.lo is not None else '-inf'} .. "
              f"{args.hi if args.hi is not None else 'inf'}")
    sigma = res["sigma"]
    print(f"{f'RSS ({sigma:g}σ)':<14} ±{res['rss_halfwidth']:.3f}  -> {rss_lo:.3f} .. {rss_hi:.3f}")
    print(f"worst-case     {wc_verdict}")
    print(f"RSS            {rss_verdict}")
    if "sim" in res:
        s = res["sim"]
        print(f"simulation     n={s['n']} mean={s['mean']:.3f} std={s['std']:.3f} "
              f"range {s['min']:.3f}..{s['max']:.3f} p0.135={s['p0_135']:.3f} p99.865={s['p99_865']:.3f}")

    both_fail = wc_verdict.startswith("FAIL") and rss_verdict.startswith("FAIL")
    return 1 if both_fail else 0


SAMPLE = """# name,nominal,tol
name,nominal,tol
plate,10,0.1
bracket,20,0.2
spacer,5,0.05
coating,3,0.3
"""


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    rows = load_rows(SAMPLE)
    assert len(rows) == 4
    res = analyze(rows)
    assert abs(res["nominal"] - 38.0) < 1e-9
    assert abs(res["worst_case"][1] - 38.65) < 1e-9, res["worst_case"]
    assert abs(res["worst_case"][0] - 37.35) < 1e-9
    assert abs(res["rss_halfwidth"] - math.sqrt(0.1425)) < 1e-9, res["rss_halfwidth"]
    assert abs(res["rss"][1] - 38.37749) < 1e-4
    assert res["contributions"][0][0] == "coating"
    assert abs(res["contributions"][0][1] - 0.09 / 0.1425) < 1e-9

    assert verdict(37.35, 38.65, 37.5, 38.5).startswith("FAIL")
    assert verdict(37.623, 38.377, 37.5, 38.5) == "PASS"

    # asymmetric tolerance: +0.2 / -0.05 on a single 10 nominal
    asym = load_rows("name,nominal,plus,minus\nslot,10,0.2,0.05\n")
    res2 = analyze(asym)
    assert res2["worst_case"] == (9.95, 10.2), res2["worst_case"]

    # simulation agrees with the analytic RSS within Monte-Carlo error
    sim = analyze(rows, sim=20000)["sim"]
    assert abs(sim["mean"] - 38.0) < 0.02, sim["mean"]
    analytic_std = math.sqrt(sum((r["plus"] ** 2) / 3 for r in rows))  # uniform per dim
    assert abs(sim["std"] - analytic_std) / analytic_std < 0.05, (sim["std"], analytic_std)

    print("self-test ok")
    return 0


def _file_error(e: OSError, out=None) -> int:
    """One line `error: <file>: <reason>`; return exit code 2."""
    import sys
    print(f"error: {getattr(e, 'filename', None) or e}: {e.strerror or e}",
          file=out if out is not None else sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        raise SystemExit(main(sys.argv[1:]))
    except OSError as e:
        raise SystemExit(_file_error(e))
