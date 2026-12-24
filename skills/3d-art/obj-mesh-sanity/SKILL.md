---
name: obj-mesh-sanity
description: Use when an OBJ mesh arrives from a scanner, a CAD export or a download and you must know if it is printable or renderable before spending time on it. Reports bounds, degenerate faces, non-manifold edges and open holes from the file itself.
---

# OBJ Mesh Sanity Check

Most broken models fail for three boring reasons: degenerate faces, edges shared by more
than two faces, and holes. All three are visible in the OBJ text without a 3D tool, so check
them in a second instead of discovering them at the slicer.

## When to use

- A mesh came from a scan, a CAD export or a marketplace and looks wrong.
- Before 3D printing: non-manifold and open edges are the usual slicer complaints.
- After decimation or boolean operations, to catch what the tool silently broke.
- Automated intake: gate a mesh asset pipeline on the exit code.

Not for: shading/UV quality, texture reference checks, or STEP/IGES CAD formats. OBJ only —
binary PLY/STL/glTF need their own parsers.

## Inputs

- One or more `.obj` files (ASCII). `.mtl` files are ignored.
- Optional `--json` for pipeline use.

## Steps

1. Run the check:

   ```bash
   python3 scripts/obj_check.py model.obj
   ```

2. Read the report in this order:
   - **bounds / size** — catch unit mistakes immediately (a 120 mm part exported in metres
     shows as 0.12 × 0.09 × 0.04).
   - **degenerate faces** — faces with a repeated vertex index or zero area. Delete them in
     the source tool; they break normals and slicers.
   - **non-manifold edges** (shared by 3+ faces) — count and a sample. These are the ones
     that make a boolean look fine and the print fail.
   - **boundary edges** (used by exactly 1 face) — the holes. A closed solid must report 0.
   - **duplicate vertices** — identical coordinates under different indices; merge them
     before running boolean ops so the topology is actually shared.
3. Fix in the source tool, re-export, re-run. Only when non-manifold = 0, degenerate = 0 and
   boundary = 0 (for a solid) is the mesh ready.
4. Record the numbers next to the asset if the pipeline needs a gate: exit code 1 covers
   non-manifold, degenerate or unreadable faces; open edges alone exit 0 with a WARN.

## Expected output

```
examples/closed.obj
  vertices 8   faces 6   triangles 12
  bounds x 0.00..1.00  y 0.00..1.00  z 0.00..1.00
  size 1.00 x 1.00 x 1.00
  degenerate 0  non-manifold 0  boundary 0  duplicate v 0
  verdict OK
```

(`examples/closed.obj` is a closed cube; any solid mesh prints the same shape of report.)

## Worked example

`examples/open_face.obj` is a cube missing its top face (8 vertices, 5 quads → 10 triangles):

```bash
$ python3 scripts/obj_check.py examples/open_face.obj
examples/open_face.obj
  vertices 8   faces 5   triangles 10
  bounds x 0.00..1.00  y 0.00..1.00  z 0.00..1.00
  size 1.00 x 1.00 x 1.00
  degenerate 0  non-manifold 0  boundary 4  duplicate v 0
  verdict WARN (open edges: 4, fill the holes or accept as a shell)
```

`examples/broken.obj` adds a degenerate triangle and a face sharing an edge with two others:

```bash
$ python3 scripts/obj_check.py examples/broken.obj
examples/broken.obj
  vertices 8   faces 7   triangles 12
  bounds x 0.00..1.00  y 0.00..1.00  z 0.00..1.00
  size 1.00 x 1.00 x 1.00
  degenerate 1  non-manifold 3  boundary 4  duplicate v 0
  verdict FAIL
```

(exit 1)

## Failure cases

- **Coincident duplicate faces** (the same triangle listed twice) read as a doubled shell
  and are *not* flagged as non-manifold. Check the `duplicate v` count and the face count
  against what the source tool should export.
- **Quad and n-gon faces** are triangulated naively (`v0,vi,vi+1`) for counting only. A
  concave n-gon can produce wrong area-based checks; the topology checks
  (manifold/boundary) are unaffected.
- **Negative (relative) indices** are supported, but a file mixing styles inconsistently is
  reported as a parse error rather than guessed.
- **Duplicate vertices** that are *almost* the same (1e-6 apart) count as distinct — this is
  the correct behaviour for a text check but means "duplicate v" is a lower bound on
  welding problems.
- **Instanced or grouped meshes** (`g`/`o` tags) are checked as one combined mesh; two
  separate shells that touch will report non-manifold edges even if each is fine alone.
  Split the file per object if that matters.
- A **non-OBJ file** (binary or STL) fails parsing and exits 2 with the offending lines.

## Verify

```bash
python3 scripts/obj_check.py --self-test
```

Builds a closed tetrahedron (asserts manifold, 0 boundary, 0 degenerate), a cube with a
missing face (asserts 4 boundary edges), a copy with a degenerate face (asserts FAIL), and a
non-OBJ file (asserts exit 2).
