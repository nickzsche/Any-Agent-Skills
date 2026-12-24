#!/usr/bin/env python3
"""Estimate triangle, vertex and asset counts in a .gltf (JSON glTF) against budgets.

Usage:
  python3 gltf_budget.py model.gltf [--max-tris 100000] [--max-materials 8] [--max-textures 8] [--json]
  python3 gltf_budget.py --self-test

Reads only the JSON .gltf (not binary .glb). Exit 0 within budget, 1 over budget, 2 on error.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def accessor_count(gltf: dict, index: int | None) -> int:
    if index is None:
        return 0
    accessors = gltf.get("accessors", [])
    if not (0 <= index < len(accessors)):
        return 0
    return int(accessors[index].get("count", 0))


def stats(gltf: dict) -> dict:
    meshes = []
    total_tris = total_verts = 0
    mode_triangles = 4  # glTF TRIANGLES mode
    for mesh in gltf.get("meshes", []):
        tris = verts = 0
        for prim in mesh.get("primitives", []):
            attrs = prim.get("attributes", {})
            pos_count = accessor_count(gltf, attrs.get("POSITION"))
            verts += pos_count
            mode = prim.get("mode", mode_triangles)
            idx_count = accessor_count(gltf, prim.get("indices"))
            if mode == mode_triangles:
                if idx_count:
                    tris += idx_count // 3
                else:
                    tris += pos_count // 3
            # other modes (strips/fans/lines/points) are ignored for triangle count
        meshes.append({"name": mesh.get("name", f"mesh{len(meshes)}"), "triangles": tris, "vertices": verts})
        total_tris += tris
        total_verts += verts
    images = gltf.get("images", [])
    textures = gltf.get("textures", [])
    return {
        "meshes": meshes,
        "triangles": total_tris,
        "vertices": total_verts,
        "materials": len(gltf.get("materials", [])),
        "textures": len(textures),
        "images": len(images),
        "nodes": len(gltf.get("nodes", [])),
    }


def check_budget(st: dict, max_tris: int, max_materials: int, max_textures: int) -> list[str]:
    issues = []
    if st["triangles"] > max_tris:
        issues.append(f"triangles {st['triangles']} exceed budget {max_tris}")
    if st["materials"] > max_materials:
        issues.append(f"materials {st['materials']} exceed budget {max_materials}")
    if st["textures"] > max_textures:
        issues.append(f"textures {st['textures']} exceed budget {max_textures}")
    return issues


def render(st: dict, issues: list[str]) -> str:
    lines = [
        f"meshes {len(st['meshes'])}, nodes {st['nodes']}, triangles {st['triangles']}, "
        f"vertices {st['vertices']}, materials {st['materials']}, textures {st['textures']} "
        f"(images {st['images']})"
    ]
    for m in sorted(st["meshes"], key=lambda x: -x["triangles"]):
        lines.append(f"  {m['name']:<24} tris {m['triangles']:>8}  verts {m['vertices']:>8}")
    if issues:
        lines.extend(f"OVER BUDGET: {i}" for i in issues)
    else:
        lines.append("within budget")
    return "\n".join(lines)


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    gltf = {
        "asset": {"version": "2.0"},
        "accessors": [{"count": 300}, {"count": 100}],
        "meshes": [
            {"name": "body", "primitives": [{"attributes": {"POSITION": 0}, "indices": 0}]},
            {"name": "eye", "primitives": [{"attributes": {"POSITION": 1}}, {"attributes": {"POSITION": 1}}]},
        ],
        "materials": [{}, {}],
        "textures": [{}],
        "images": [{"uri": "a.png"}, {"uri": "b.png"}],
        "nodes": [{}, {}, {}],
    }
    st = stats(gltf)
    assert st["triangles"] == 100 + 33 + 33, st  # 300 idx /3; two 100-vert unindexed prims /3
    assert st["vertices"] == 300 + 100 + 100, st
    assert st["materials"] == 2 and st["textures"] == 1 and st["images"] == 2
    assert check_budget(st, 1000, 8, 8) == []
    issues = check_budget(st, 100, 1, 0)
    assert len(issues) == 3, issues
    assert "within budget" in render(st, [])
    print("self-test ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("gltf", nargs="?")
    ap.add_argument("--max-tris", type=int, default=100000)
    ap.add_argument("--max-materials", type=int, default=8)
    ap.add_argument("--max-textures", type=int, default=8)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if not args.gltf:
        ap.print_help()
        return 2
    try:
        path = Path(args.gltf)
        if path.suffix.lower() == ".glb":
            print("error: .glb is binary; export .gltf JSON or convert first", file=sys.stderr)
            return 2
        gltf = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(gltf, dict) or "meshes" not in gltf:
            print("error: not a glTF JSON document (no meshes)", file=sys.stderr)
            return 2
        st = stats(gltf)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    issues = check_budget(st, args.max_tris, args.max_materials, args.max_textures)
    if args.json:
        print(json.dumps({"stats": st, "issues": issues}, indent=2))
    else:
        print(render(st, issues))
    return 1 if issues else 0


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
