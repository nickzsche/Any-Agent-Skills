---
name: stl-watertight-check
description: Use when a 3D-print STL needs a watertightness check before slicing or sending to a printer.
---

# STL Watertight Check

Reads an ASCII or binary STL and reports triangle count, open edges,
non-manifold edges, winding clashes, degenerate triangles, signed volume, and
bounding box. A mesh is called watertight when every edge is shared by exactly
two triangles. It does not repair geometry or check printability rules such as
overhangs and minimum wall thickness.

## When to use

- Pre-slicer sanity check: a file loads in the viewer but prints hollow or fails
  in the slicer with "not manifold".
- Auditing an exported game asset or CAD part before upload.
- Confirming a voxel remesh or boolean operation produces a closed surface.
- Comparing two exports of the same model for flipped normals.

Not for: STEP/OBJ/3MF files, mesh repair, or self-intersection detection. Convert
to STL first.

## Inputs

- Path to a `.stl` file, ASCII or binary (auto-detected: a `solid` header with
  no NUL bytes in the first 1 KiB is treated as ASCII).
- Optional `--json`.

## Steps

1. Run the script on the STL.
2. Check `watertight yes/no` first — `NO` means open edges > 0 or non-manifold
   edges > 0.
3. `open edges` counts boundary edges (one triangle). A single missing face
   shows as 3 open edges on a tetrahedron.
4. `non-manifold` counts edges used by 3+ triangles — usually duplicate faces
   or overlapping shells.
5. `winding clashes` flags pairs of triangles traversing the same edge in both
   directions, the signature of flipped normals that some slicers fix silently.
6. `volume` is unsigned and only meaningful for closed meshes; if it reads 0 on
   an open mesh, that is expected, not a bug.

## Expected output

Seven labelled lines plus exit code 0 for watertight, 1 otherwise. `--json`
returns the same keys (`triangles`, `open_edges`, `nonmanifold_edges`,
`inconsistent_winding_pairs`, `degenerate_triangles`, `watertight`, `volume`,
`bounds`).

## Worked example

```bash
$ python3 scripts/stl_check.py examples/open_tetra.stl
STL check: examples/open_tetra.stl
triangles        3
watertight       NO
open edges       3
non-manifold     0
winding clashes  0
degenerate tris  0
volume           0.0 (unit^3, unsigned)
bounds           [0.0, 0.0, 0.0] .. [1.0, 1.0, 1.0]
```

A tetrahedron with one of four faces deleted: 3 open edges (the triangle that
was removed), no non-manifold edges, volume 0 because the shell is open. Exit
code 1.

## Failure cases

- **ASCII with a `solid` name but binary body** (some exporters lie): if the
  file has NUL bytes in the header it is parsed as binary; otherwise a mislabeled
  binary file throws `binary STL truncated` or yields garbage triangles.
- **STL stores no shared vertices**: identical positions are matched after
  rounding to 1e-6, so separate shells touching at a seam count as edges; tiny
  mismatches at that scale can split edges and show as open.
- **Multiple separate closed shells** (e.g. a body plus loose screws) are
  reported watertight when each shell is closed; that is valid for printing.
- **Self-intersections** are not detected — a watertight report does not prove
  the interior is sane.
- **Units**: STL is unitless; `volume` is in whatever units the coordinates use.
  A 1-unit cube is 1.0, whether mm or inches.

## Verify

```bash
python3 scripts/stl_check.py --self-test
```

The self-test writes a closed tetrahedron (expects 4 triangles, watertight,
volume ≈ 0.1667), a 3-face version (expects 3 open edges), and a binary
round-trip of the same tetrahedron; all three must analyse identically.
