---
name: json-shape-diff
description: Use when comparing two JSON API responses or fixtures to see what fields were added, removed or changed type before deploying a parser change. Reports field paths and types, not values.
---

# JSON Shape Diff

A parser breaks because a field changed type or vanished, not because a value differs.
This walks two JSON documents, flattens them to dotted paths with types, and reports
missing, added and type-changed paths. Arrays are summarized by the union of element
shapes so one added field inside an array item is still visible.

## When to use

- Comparing an API response before and after a deploy or upgrade.
- Checking that a fixture still matches the current production response shape.
- Reviewing a schema change PR against sample payloads.
- Comparing two endpoints expected to return the same contract.
- Sanity-checking a migration output against its input document.

Not for: validating against JSON Schema (use a schema validator), numeric tolerance
checks, or recursive document diffing by value.

## Inputs

- Two JSON files (old and new), valid JSON, UTF-8.
- Optional `--json` for machine-readable output.

## Steps

1. **Save both documents** as JSON files (one object per file; arrays at top level are
   compared by element field paths).
2. **Run the diff**:

   ```bash
   python3 scripts/json_shape_diff.py old.json new.json
   ```

3. **Classify each line**:
   - `MISSING` — present in old, gone in new: a consumer will get null/undefined. Add a
     fallback or keep the field.
   - `ADDED` — new in new: usually safe, but check strict consumers and `additionalProperties: false`.
   - `TYPE` — a value changed type (often `number -> string` from a serialization change
     or nullable value). This is the breaking one.
4. **Inspect suspicious paths in the payload** — for `user.tags[]` changes, look at a
   few array elements to confirm the field is populated, not just present once.
5. **Re-run after fixes**; exit code 0 means shapes match.

## Expected output

```
TYPE     count  (number -> string)
ADDED    user.email  (string)
ADDED    user.tags[].v  (number)
3 differences
```

Exit status: 0 when shapes match, 1 when differences exist, 2 on parse error.

## Worked example

`examples/old.json` and `examples/new.json` differ in `count`, a new `user.email`, and
a new `v` field inside array items:

```bash
$ python3 scripts/json_shape_diff.py examples/old.json examples/new.json
TYPE     count  (number -> string)
ADDED    user.email  (string)
ADDED    user.tags[].v  (number)
3 differences
```

`count` changing from number to string is the one to fix before release; the two
additions are additive and safe if consumers ignore unknown fields.

## Failure cases

- **Arrays summarized by union**: if one of 100 items has a new field, it appears as an
  added path — inspect the frequency before treating it as a contract change. Empty
  arrays report `array<empty>`.
- **Heterogeneous values**: `1` and `1.0` are both `number`; int vs float changes are
  not detected. Type changes inside an array field collapse to `number|string`.
- **Top-level scalars or arrays** work, but dotted paths for keys containing dots are
  ambiguous (`a.b` vs `{"a.b": ...}`); this is a display limitation.
- **Invalid JSON** exits 2 with the parser error; fix or re-export the file first.
- **Nullability** shows as `null|string` only if some element/path sample is null; a
  nullable field that is non-null in both samples looks unchanged.

## Verify

```bash
python3 scripts/json_shape_diff.py --self-test
```

Asserts added field `user.email`, added nested array field `user.tags[].v`, type change
on `count`, union of array element types (`number|string`), and that identical shapes
render "shapes match".
