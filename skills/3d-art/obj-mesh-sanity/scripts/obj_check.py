#!/usr/bin/env python3
"""Topology sanity checks for ASCII OBJ meshes.

Usage:
  python3 obj_check.py model.obj [more.obj ...] [--json]
  python3 obj_check.py --self-test

Stdlib only. No 3D library required.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path


def parse_obj(text: str) -> tuple[list[tuple[float, float, float]], list[list[int]]]:
    verts: list[tuple[float, float, float]] = []
    faces: list[list[int]] = []
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        tag = parts[0]
        if tag == "v":
            if len(parts) < 4:
                raise ValueError(f"line {lineno}: vertex needs 3 coordinates")
            try:
                verts.append((float(parts[1]), float(parts[2]), float(parts[3])))
            except ValueError as exc:
                raise ValueError(f"line {lineno}: bad vertex ({exc})") from exc
        elif tag == "f":
            if len(parts) < 4:
                raise ValueError(f"line {lineno}: face needs at least 3 vertices")
            idx = []
            for token in parts[1:]:
                head = token.split("/")[0]
                try:
                    i = int(head)
                except ValueError as exc:
                    raise ValueError(f"line {lineno}: bad face index {token!r}") from exc
                if i < 0:
                    i = len(verts) + i + 1
                if not 1 <= i <= len(verts):
                    raise ValueError(f"line {lineno}: face index {i} out of range")
                idx.append(i - 1)
            faces.append(idx)
    if not verts:
        raise ValueError("no vertices found (is this really an OBJ file?)")
    return verts, faces


def triangulate(face: list[int]) -> list[tuple[int, int, int]]:
    return [(face[0], face[i], face[i + 1]) for i in range(1, len(face) - 1)]


def analyse(verts, faces) -> dict:
    triangles = [t for f in faces for t in triangulate(f)]
    edge_faces: Counter = Counter()
    degenerate = 0
    for a, b, c in triangles:
        if a == b or b == c or a == c:
            degenerate += 1
            continue
        for e in ((a, b), (b, c), (c, a)):
            edge_faces[tuple(sorted(e))] += 1

    non_manifold = sum(1 for n in edge_faces.values() if n > 2)
    boundary = sum(1 for n in edge_faces.values() if n == 1)
    dup_verts = len(verts) - len({tuple(round(c, 9) for c in v) for v in verts})

    xs = [v[0] for v in verts]
    ys = [v[1] for v in verts]
    zs = [v[2] for v in verts]
    size = (max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs))

    if degenerate or non_manifold:
        verdict = "FAIL"
    elif boundary:
        verdict = f"WARN (open edges: {boundary}, fill the holes or accept as a shell)"
    else:
        verdict = "OK"
    return {
        "vertices": len(verts), "faces": len(faces), "triangles": len(triangles),
        "bounds": {"x": (min(xs), max(xs)), "y": (min(ys), max(ys)), "z": (min(zs), max(zs))},
        "size": size, "degenerate": degenerate, "non_manifold": non_manifold,
        "boundary": boundary, "duplicate_vertices": dup_verts, "verdict": verdict,
    }


def render(name: str, r: dict) -> str:
    b = r["bounds"]
    return "\n".join([
        f"{name}",
        f"  vertices {r['vertices']}   faces {r['faces']}   triangles {r['triangles']}",
        f"  bounds x {b['x'][0]:.2f}..{b['x'][1]:.2f}  y {b['y'][0]:.2f}..{b['y'][1]:.2f}  "
        f"z {b['z'][0]:.2f}..{b['z'][1]:.2f}",
        f"  size {r['size'][0]:.2f} x {r['size'][1]:.2f} x {r['size'][2]:.2f}",
        f"  degenerate {r['degenerate']}  non-manifold {r['non_manifold']}  "
        f"boundary {r['boundary']}  duplicate v {r['duplicate_vertices']}",
        f"  verdict {r['verdict']}",
    ])


def check_file(path: Path) -> dict:
    text = path.read_text(encoding="utf-8", errors="strict")
    verts, faces = parse_obj(text)
    return analyse(verts, faces)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="*")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    if args.self_test:
        return self_test()
    if not args.files:
        ap.error("give at least one .obj file")

    worst = 0
    out = {}
    for f in args.files:
        try:
            r = check_file(Path(f))
        except (OSError, ValueError, UnicodeDecodeError) as exc:
            print(f"error: {f}: {exc}", file=sys.stderr)
            worst = max(worst, 2)
            continue
        out[f] = r
        if not args.json:
            print(render(f, r))
        if r["verdict"].startswith("FAIL"):
            worst = max(worst, 1)
    if args.json:
        print(json.dumps(out, indent=2))
    return worst


TETRA = """v 0 0 0
v 1 0 0
v 0 1 0
v 0 0 1
f 1 3 2
f 1 2 4
f 1 4 3
f 2 3 4
"""

CUBE_OPEN = """v 0 0 0
v 1 0 0
v 1 1 0
v 0 1 0
v 0 0 1
v 1 0 1
v 1 1 1
v 0 1 1
f 1 2 3 4
f 1 2 6 5
f 2 3 7 6
f 3 4 8 7
f 4 1 5 8
"""

CUBE_BROKEN = CUBE_OPEN + "f 1 1 3\nf 1 2 3\n"


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    v, f = parse_obj(TETRA)
    r = analyse(v, f)
    assert r["vertices"] == 4 and r["triangles"] == 4, r
    assert r["non_manifold"] == 0 and r["boundary"] == 0 and r["degenerate"] == 0, r
    assert r["verdict"] == "OK", r
    assert abs(r["size"][0] - 1.0) < 1e-9

    v, f = parse_obj(CUBE_OPEN)
    r = analyse(v, f)
    assert r["vertices"] == 8 and r["triangles"] == 10, r
    assert r["boundary"] == 4, r
    assert r["verdict"].startswith("WARN"), r

    v, f = parse_obj(CUBE_BROKEN)
    r = analyse(v, f)
    assert r["degenerate"] == 1, r
    assert r["non_manifold"] >= 1, r
    assert r["verdict"] == "FAIL", r

    # relative (negative) indices resolve like absolute ones; coincident duplicate faces
    # count as a doubled shell rather than non-manifold geometry
    v, f = parse_obj("v 0 0 0\nv 1 0 0\nv 0 1 0\nv 0 0 0\nf -4 -3 -2\nf 1 2 3\n")
    r = analyse(v, f)
    assert r["duplicate_vertices"] == 1, r
    assert r["triangles"] == 2 and r["non_manifold"] == 0, r

    for bad in ("f 1 2 3\n", "v 0 0 0\nf 1 2 9\n", "v 0 0\nf 1 1 1\n"):
        try:
            parse_obj(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"{bad!r} should be rejected")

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
