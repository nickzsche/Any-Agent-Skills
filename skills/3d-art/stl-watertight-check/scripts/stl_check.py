#!/usr/bin/env python3
"""Check an STL mesh (ASCII or binary) for watertightness and print basic stats.

Usage:
  python3 stl_check.py model.stl [--json]
  python3 stl_check.py --self-test
"""
from __future__ import annotations

import argparse
import json
import math
import struct
import sys
from collections import Counter
from pathlib import Path

def read_ascii(text: str) -> list[tuple]:
    tris = []
    cur: list[tuple[float, float, float]] = []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) == 4 and parts[0] == "vertex":
            cur.append((float(parts[1]), float(parts[2]), float(parts[3])))
            if len(cur) == 3:
                tris.append(tuple(cur))
                cur = []
    return tris


def read_binary(data: bytes) -> list[tuple]:
    if len(data) < 84:
        raise ValueError("binary STL too short")
    count = struct.unpack_from("<I", data, 80)[0]
    if len(data) < 84 + count * 50:
        raise ValueError("binary STL truncated")
    tris = []
    off = 84
    for _ in range(count):
        vals = struct.unpack_from("<12f", data, off)
        tris.append(((vals[3], vals[4], vals[5]), (vals[6], vals[7], vals[8]), (vals[9], vals[10], vals[11])))
        off += 50
    return tris


def load(path: Path) -> list[tuple]:
    data = path.read_bytes()
    if data[:5].lower() == b"solid" and b"\x00" not in data[:1024]:
        return read_ascii(data.decode("utf-8", errors="ignore"))
    return read_binary(data)


def q(v: tuple, nd: int = 6) -> tuple:
    return tuple(round(c, nd) for c in v)


def analyse(tris: list[tuple]) -> dict:
    edges: Counter = Counter()
    directed: Counter = Counter()
    volume = 0.0
    lo = [math.inf] * 3
    hi = [-math.inf] * 3
    degenerate = 0
    for a, b, c in tris:
        for p in (a, b, c):
            for i in range(3):
                lo[i] = min(lo[i], p[i])
                hi[i] = max(hi[i], p[i])
        ka, kb, kc = q(a), q(b), q(c)
        if len({ka, kb, kc}) < 3:
            degenerate += 1
        for u, v in ((ka, kb), (kb, kc), (kc, ka)):
            edges[tuple(sorted((u, v)))] += 1
            directed[(u, v)] += 1
        volume += (
            a[0] * (b[1] * c[2] - b[2] * c[1])
            - a[1] * (b[0] * c[2] - b[2] * c[0])
            + a[2] * (b[0] * c[1] - b[1] * c[0])
        ) / 6.0
    open_edges = sum(1 for n in edges.values() if n == 1)
    nonmanifold = sum(1 for n in edges.values() if n > 2)
    flipped = sum(1 for (u, v), n in directed.items() if n > 1 and directed.get((v, u), 0) > 0)
    closed = bool(tris) and open_edges == 0 and nonmanifold == 0
    return {
        "triangles": len(tris),
        "open_edges": open_edges,
        "nonmanifold_edges": nonmanifold,
        "inconsistent_winding_pairs": flipped,
        "degenerate_triangles": degenerate,
        "watertight": closed,
        "volume": round(abs(volume), 4),
        "bounds": [[round(x, 3) for x in lo], [round(x, 3) for x in hi]],
    }


def write_ascii(path: Path, tris: list[tuple]) -> None:
    lines = ["solid test"]
    for a, b, c in tris:
        lines.append("  facet normal 0 0 0")
        lines.append("    outer loop")
        for p in (a, b, c):
            lines.append(f"      vertex {p[0]} {p[1]} {p[2]}")
        lines.append("    endloop")
        lines.append("  endfacet")
    lines.append("endsolid test")
    path.write_text("\n".join(lines) + "\n")


def tet() -> list[tuple]:
    v0, v1, v2, v3 = (0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)
    return [
        (v0, v2, v1),
        (v0, v1, v3),
        (v0, v3, v2),
        (v1, v2, v3),
    ]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("path", nargs="?")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if a.self_test:
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "tet.stl"
            write_ascii(p, tet())
            res = analyse(load(p))
            assert res["triangles"] == 4 and res["watertight"], res
            assert abs(res["volume"] - 1 / 6) < 1e-3, res
            # drop one face: 3 open edges
            p2 = Path(td) / "open.stl"
            write_ascii(p2, tet()[:-1])
            res2 = analyse(load(p2))
            assert res2["open_edges"] == 3 and not res2["watertight"], res2
            # binary round-trip
            p3 = Path(td) / "tet.stl.bin"
            raw = bytearray(b"\0" * 80) + struct.pack("<I", 4)
            for tri in tet():
                raw += struct.pack("<12f", 0, 0, 0, *tri[0], *tri[1], *tri[2]) + b"\0\0"
            p3.write_bytes(bytes(raw))
            res3 = analyse(load(p3))
            assert res3["triangles"] == 4 and res3["watertight"], res3
        print("self-test ok")
        return 0

    if not a.path:
        ap.error("path is required")
    res = analyse(load(Path(a.path)))
    if a.json:
        print(json.dumps(res, indent=2))
    else:
        print(f"STL check: {a.path}")
        print(f"triangles        {res['triangles']}")
        print(f"watertight       {'yes' if res['watertight'] else 'NO'}")
        print(f"open edges       {res['open_edges']}")
        print(f"non-manifold     {res['nonmanifold_edges']}")
        print(f"winding clashes  {res['inconsistent_winding_pairs']}")
        print(f"degenerate tris  {res['degenerate_triangles']}")
        print(f"volume           {res['volume']} (unit^3, unsigned)")
        print(f"bounds           {res['bounds'][0]} .. {res['bounds'][1]}")
    return 0 if res["watertight"] else 1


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
