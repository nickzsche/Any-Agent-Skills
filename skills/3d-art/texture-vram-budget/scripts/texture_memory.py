#!/usr/bin/env python3
"""Estimate VRAM for a texture with mipmaps and suggest a smaller format if it busts a budget.

Usage:
  python3 texture_memory.py --size 4096 --channels 4 [--format rgb565|rgba8|rgba16f|bc1|bc3|bc7] [--count 1] [--budget-mb 256] [--json]
  python3 texture_memory.py --self-test
"""
from __future__ import annotations

import argparse
import json

BITS = {"rgba8": 32, "rgb565": 16, "rgba16f": 64, "bc1": 4, "bc3": 8, "bc7": 8}


def vram(size: int, fmt: str, count: int = 1) -> dict:
    if size <= 0 or size & (size - 1):
        raise ValueError("size must be a positive power of two")
    bpp = BITS[fmt]
    base = size * size * bpp / 8
    total = base * (4 / 3)  # full mip chain adds a third
    return {"format": fmt, "bits_per_pixel": bpp, "base_mib": round(base / 2**20, 2),
            "with_mips_mib": round(total / 2**20, 2), "count": count,
            "total_mib": round(total * count / 2**20, 2)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--size", type=int, help="width in pixels (square)")
    ap.add_argument("--format", choices=sorted(BITS), default="rgba8")
    ap.add_argument("--count", type=int, default=1, help="number of textures (array layers or files)")
    ap.add_argument("--budget-mb", type=float, help="warn when total exceeds this")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if a.self_test:
        r = vram(2048, "rgba8")
        assert r["base_mib"] == 16.0 and r["with_mips_mib"] == 21.33, r
        c = vram(2048, "bc1", count=6)
        assert c["base_mib"] == 2.0 and c["total_mib"] == 16.0, c
        f = vram(512, "rgba16f")
        assert f["base_mib"] == 2.0, f
        try:
            vram(1000, "rgba8")
            raise AssertionError("expected ValueError")
        except ValueError:
            pass
        print("self-test ok")
        return 0

    if a.size is None:
        ap.error("pass --size")
    r = vram(a.size, a.format, a.count)
    over = a.budget_mb is not None and r["total_mib"] > a.budget_mb
    if over:
        alt = next((fmt for fmt in ("bc1", "bc7", "rgb565") if fmt != a.format
                    and vram(a.size, fmt, a.count)["total_mib"] <= a.budget_mb), None)
        r["over_budget"] = True
        r["fits_instead"] = alt
    if a.json:
        print(json.dumps(r, indent=2))
        return 0
    print(f"Texture {a.size}x{a.size} {a.format} x{a.count}")
    print(f"base mip         {r['base_mib']} MiB")
    print(f"with mip chain   {r['with_mips_mib']} MiB each")
    print(f"total            {r['total_mib']} MiB")
    if over:
        print(f"OVER BUDGET ({a.budget_mb:g} MiB)")
        print(f"fits instead     {r['fits_instead'] or 'nothing at this size; halve the resolution'}")
    return 1 if over else 0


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
