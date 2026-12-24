#!/usr/bin/env python3
"""Sample size for a proportion survey, with optional finite-population correction.

Usage:
  python3 sample_size.py --confidence 95 --margin 5 --proportion 50
  python3 sample_size.py --confidence 95 --margin 5 --population 1000 --json
  python3 sample_size.py --self-test
"""
from __future__ import annotations

import argparse
import json
import math
import sys

Z = {90: 1.645, 95: 1.96, 99: 2.576}


def sample_size(confidence: int, margin: float, proportion: float = 0.5,
                population: int | None = None) -> tuple[int, float]:
    """Return (required n, uncorrected n0). margin and proportion are fractions."""
    if confidence not in Z:
        raise ValueError(f"confidence must be one of {sorted(Z)}")
    if not 0 < margin < 1:
        raise ValueError("margin must be between 0 and 1 (e.g. 0.05)")
    if not 0 < proportion < 1:
        raise ValueError("proportion must be between 0 and 1")
    z = Z[confidence]
    n0 = z * z * proportion * (1 - proportion) / (margin * margin)
    if population is None:
        n = n0
    else:
        if population <= 0:
            raise ValueError("population must be positive")
        n = n0 / (1 + (n0 - 1) / population)
    return math.ceil(n), n0


def render(conf: int, margin: float, prop: float, pop: int | None,
           n: int, n0: float) -> str:
    lines = [
        "Survey sample size",
        f"confidence      {conf}%",
        f"margin of error +/-{margin * 100:g}%",
        f"expected rate   {prop * 100:g}%",
    ]
    if pop is None:
        lines.append("population      unlimited")
        lines.append(f"sample needed   {n}")
    else:
        lines.append(f"population      {pop:,}")
        lines.append(f"sample needed   {n} (uncorrected {math.ceil(n0)})")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--confidence", type=int, default=95, choices=sorted(Z))
    ap.add_argument("--margin", type=float, default=5.0,
                    help="margin of error in percent, e.g. 5 for +/-5%%")
    ap.add_argument("--proportion", type=float, default=50.0,
                    help="expected rate in percent; 50 is most conservative")
    ap.add_argument("--population", type=int, default=None)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if args.self_test:
        assert sample_size(95, 0.05, 0.5)[0] == 385
        assert sample_size(95, 0.05, 0.5, 1000)[0] == 278
        assert round(sample_size(95, 0.05, 0.5, 1000)[1], 2) == 384.16
        assert sample_size(90, 0.05, 0.5)[0] == 271
        assert sample_size(99, 0.05, 0.5)[0] == 664
        assert sample_size(95, 0.03, 0.5)[0] == 1068
        assert sample_size(95, 0.05, 0.8)[0] == 246
        try:
            sample_size(95, 1.5)
        except ValueError:
            pass
        else:  # pragma: no cover
            raise AssertionError("margin > 1 must fail")
        print("self-test ok")
        return 0

    try:
        n, n0 = sample_size(args.confidence, args.margin / 100,
                            args.proportion / 100, args.population)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps({"confidence": args.confidence, "margin_pct": args.margin,
                          "proportion_pct": args.proportion,
                          "population": args.population, "sample": n,
                          "uncorrected": round(n0, 2)}, indent=2))
    else:
        print(render(args.confidence, args.margin / 100, args.proportion / 100,
                     args.population, n, n0))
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
