---
name: gltf-primitive-budget
description: Use when a .gltf model may be too heavy for a web, mobile or engine budget and you need triangle, vertex, material and texture counts per mesh. Reads the JSON .gltf, reports totals and flags budgets exceeded.
---

# glTF Primitive Budget

A model that looks light in the viewport can carry 200k hidden triangles across
sub-meshes and ten materials. This reads a JSON `.gltf`, counts triangles and vertices
per mesh (indexed and non-indexed primitives), counts materials/textures/images/nodes,
and flags anything over the budgets you set.

## When to use

- Checking an exported `.gltf` against a scene budget before importing to a game engine
  or uploading to a web viewer.
- Finding which mesh/primitive is responsible for an over-budget model.
- Comparing LOD candidates or export settings.
- Pre-flight check in a 3D asset pipeline (after glTF export, before packaging).

Not for: binary `.glb` files (convert with `gltf-transform`/Blender or export `.gltf`
first), Draco/meshopt compressed sizes (counts are uncompressed geometry), texture
dimensions/file sizes, or GPU memory estimation beyond counts.

## Inputs

- A valid JSON `.gltf` file (`"version": "2.0"` typical).
- Budgets: `--max-tris` (default 100000), `--max-materials` (default 8),
  `--max-textures` (default 8).

## Steps

1. **Export as `.gltf` (JSON, separate buffers/textures)** rather than `.glb` for the
   check. If you only have `.glb`, open it in Blender or `gltf-transform` and export
   `.gltf`; the script refuses `.glb` with exit 2.
2. **Run the report**:

   ```bash
   python3 scripts/gltf_budget.py model.gltf --max-tris 80000 --max-materials 4 --max-textures 4
   ```

3. **Read per-mesh lines** sorted by triangle count. The top mesh is the target for
   decimation or splitting.
4. **Count rules**:
   - Indexed primitive: triangles = `indices accessor count / 3`.
   - Non-indexed: triangles = `POSITION accessor count / 3`.
   - Vertices: sum of `POSITION` accessor counts across primitives.
   - Materials/textures/images: top-level array lengths.
5. **Fix over-budget models**: one material atlas instead of per-part materials, bake
   normal maps into textures, merge duplicate primitives, decimate the top mesh, or
   split into LODs if meant for large scenes.
6. **Re-run** until exit code 0 ("within budget").

## Expected output

```
meshes 2, nodes 3, triangles 1800, vertices 5400, materials 3, textures 2 (images 2)
  body                     tris     1000  verts     3000
  eyes                     tris      800  verts     2400
OVER BUDGET: materials 3 exceed budget 2
```

Exit status: 0 within budget, 1 over budget, 2 on parse errors or `.glb` input.

## Worked example

`examples/sample.gltf` has an indexed body mesh (3000 indices → 1000 tris) and an
unindexed eyes mesh of two 1200-vertex primitives (800 tris total), 3 materials and
2 textures, run with tight budgets:

```bash
$ python3 scripts/gltf_budget.py examples/sample.gltf --max-tris 2000 --max-materials 2 --max-textures 2
meshes 2, nodes 3, triangles 1800, vertices 5400, materials 3, textures 2 (images 2)
  body                     tris     1000  verts     3000
  eyes                     tris      800  verts     2400
OVER BUDGET: materials 3 exceed budget 2
```

Triangles are under 2000, but the material count is 3 > 2; merge two of them (or raise
the materials budget) and re-run.

## Failure cases

- **`.glb` rejected**: binary glTF stores JSON in a chunk; the script reads JSON only.
  Convert or export `.gltf`.
- **Non-triangle primitive modes** (strips, fans, lines, points) are not counted as
  triangles; a model built on triangle strips will under-report triangles. Convert to
  triangles on export or count strip indices separately.
- **Draco/meshopt compression** in extensions still has full accessor counts here;
  byte size savings do not change triangle counts.
- **Instancing/nodes**: the same mesh referenced by multiple nodes counts once in the
  meshes total, but renders once per instance. Budget by rendered instances too.
- **Morph targets and skinning** add vertex attributes not size-checked here; vertex
  counts reflect only POSITION.
- **Invalid JSON / missing accessors** exit 2 or count 0 for that primitive rather than
  crashing.

## Verify

```bash
python3 scripts/gltf_budget.py --self-test
```

Asserts indexed and non-indexed triangle math (3000 indices → 1000 tris; two 1200-vert
primitives → 800 tris), vertex sum, material/texture/image counts, budget pass and
fail cases across all three limits, and render output.
