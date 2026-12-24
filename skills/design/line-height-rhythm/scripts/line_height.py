#!/usr/bin/env python3
"""Snap line-height to a half-baseline so text blocks share one grid."""
import argparse
import json

BASELINE = 8.0  # px; common 4/8 px grid


def snap(font_px, baseline=BASELINE):
    if font_px <= 0 or baseline <= 0:
        raise ValueError("font size and baseline must be > 0")
    unitless = 1.5  # starting point for body text
    target = font_px * unitless
    lines = max(1, round(target / baseline))
    height = lines * baseline
    return {"font_px": font_px, "line_height_px": height, "unitless": height / font_px,
            "baseline_units": lines}


def table(font_sizes, baseline=BASELINE):
    return [snap(f, baseline) for f in font_sizes]


def report(rows):
    print(f"{'font':>6}{'line-height':>13}{'unitless':>10}{'grid':>7}")
    for r in rows:
        flag = "" if 1.2 <= r["unitless"] <= 1.7 else "  <-- awkward ratio, adjust size"
        print(f"{r['font_px']:>6g}{r['line_height_px']:>13g}{r['unitless']:>10.2f}{r['baseline_units']:>6g}u{flag}")


def self_test():
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    r = snap(16)
    assert r["line_height_px"] == 24 and r["baseline_units"] == 3, r
    r = snap(14)
    assert r["line_height_px"] == 24 or r["line_height_px"] == 16, r
    for f in (12, 13, 14, 16, 18, 20, 24, 32, 48):
        rr = snap(f)
        assert rr["line_height_px"] % BASELINE == 0 and rr["line_height_px"] > f, rr
    try:
        snap(0)
    except ValueError:
        pass
    else:
        raise AssertionError("zero font not rejected")
    print("self-test ok")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--font", type=float, action="append", help="font size in px; repeatable")
    ap.add_argument("--baseline", type=float, default=BASELINE, help="grid unit in px")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    sizes = a.font or [12, 14, 16, 18, 20, 24, 32, 48]
    rows = table(sizes, a.baseline)
    if a.json:
        print(json.dumps(rows, indent=2))
    else:
        report(rows)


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
