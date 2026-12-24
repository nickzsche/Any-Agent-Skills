#!/usr/bin/env python3
"""O-ring gland check: squeeze, groove fill and stretch."""
import argparse
import json
import math


def gland(cs, width, depth, free_id=None, groove_id=None):
    if min(cs, width, depth) <= 0:
        raise ValueError("cross-section, width and depth must be > 0")
    if width < cs:
        raise ValueError("groove is narrower than the O-ring cross-section")
    squeeze = (cs - depth) / cs * 100.0
    # groove cross-section area vs ring area (radial gland, rectangular groove)
    ring_area = math.pi * cs * cs / 4.0
    fill = ring_area / (width * depth) * 100.0
    stretch = None
    if free_id and groove_id is not None:
        if min(free_id, groove_id) <= 0:
            raise ValueError("diameters must be > 0")
        stretch = (free_id - groove_id) / groove_id * 100.0
    warns = []
    if squeeze < 10:
        warns.append("squeeze too low: may not seal")
    if squeeze > 35:
        warns.append("squeeze too high: ring may not fit, high friction")
    if fill > 85:
        warns.append("groove over-filled: no room for thermal swell")
    if stretch is not None and not (1 <= stretch <= 5):
        warns.append("stretch outside 1-5 % band")
    return {"squeeze_pct": squeeze, "fill_pct": fill, "stretch_pct": stretch, "warnings": warns}


def report(cs, width, depth, **kw):
    r = gland(cs, width, depth, **kw)
    print(f"O-ring cs {cs} mm in {width} x {depth} mm gland")
    print(f"squeeze          {r['squeeze_pct']:.1f} %")
    print(f"groove fill      {r['fill_pct']:.1f} %")
    if r["stretch_pct"] is not None:
        print(f"stretch          {r['stretch_pct']:.1f} %")
    print("; ".join(r["warnings"]) if r["warnings"] else "OK")
    return r


def self_test():
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    r = gland(2.62, 3.6, 2.0, 9.19, 8.9)
    assert abs(r["squeeze_pct"] - 23.664) < 0.01, r
    assert abs(r["fill_pct"] - 74.879) < 0.01, r
    assert abs(r["stretch_pct"] - 3.26) < 0.01, r
    assert not r["warnings"], r
    assert any("low" in w for w in gland(2.62, 3.6, 2.62)["warnings"])
    assert any("over-filled" in w for w in gland(2.62, 2.7, 2.2)["warnings"])
    try:
        gland(2.62, 2.0, 2.0)
    except ValueError:
        pass
    else:
        raise AssertionError("narrow groove not rejected")
    print("self-test ok")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--self-test", action="store_true")
    p.add_argument("--cs-mm", type=float)
    p.add_argument("--groove-width-mm", type=float)
    p.add_argument("--groove-depth-mm", type=float)
    p.add_argument("--free-id-mm", type=float)
    p.add_argument("--groove-id-mm", type=float)
    p.add_argument("--json", action="store_true")
    a = p.parse_args()
    if a.self_test:
        return self_test()
    if not all((a.cs_mm, a.groove_width_mm, a.groove_depth_mm)):
        p.error("--cs-mm, --groove-width-mm and --groove-depth-mm are required")
    r = gland(a.cs_mm, a.groove_width_mm, a.groove_depth_mm, a.free_id_mm, a.groove_id_mm)
    if a.json:
        print(json.dumps(r, indent=2))
    else:
        report(a.cs_mm, a.groove_width_mm, a.groove_depth_mm,
               free_id=a.free_id_mm, groove_id=a.groove_id_mm)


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
