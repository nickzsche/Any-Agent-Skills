#!/usr/bin/env python3
"""Compare the shape of two JSON documents (fields and types, not values).

Usage:
  python3 json_shape_diff.py old.json new.json [--json]
  python3 json_shape_diff.py --self-test

Exit 0 when shapes match, 1 when differences exist, 2 on parse error.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

TYPES = {type(None): "null", bool: "bool", int: "number", float: "number", str: "string"}


def typename(value) -> str:
    if isinstance(value, dict):
        return "object"
    if isinstance(value, list):
        return "array"
    return TYPES.get(type(value), type(value).__name__)


def flatten(value, prefix: str = "") -> dict[str, str]:
    """Map dotted-path -> type. Arrays use `[]`; element shapes are unioned."""
    out: dict[str, str] = {}
    if isinstance(value, dict):
        for key, child in value.items():
            path = f"{prefix}.{key}" if prefix else key
            merge(out, flatten(child, path))
    elif isinstance(value, list):
        path = f"{prefix}[]"
        if not value:
            out[path] = "array<empty>"
        else:
            for item in value:
                if isinstance(item, (dict, list)):
                    merge(out, flatten(item, path))
                else:
                    out[path] = merge_type(out.get(path), typename(item))
    else:
        out[prefix] = typename(value)
    return out


def merge_type(old: str | None, new: str) -> str:
    if old is None:
        return new
    if old == new:
        return new
    parts = set(old.split("|")) | {new}
    return "|".join(sorted(parts))


def merge(target: dict[str, str], incoming: dict[str, str]) -> None:
    for k, v in incoming.items():
        target[k] = merge_type(target.get(k), v)


def diff_shapes(old: dict[str, str], new: dict[str, str]) -> list[tuple[str, str, str]]:
    changes: list[tuple[str, str, str]] = []
    for path in sorted(set(old) | set(new)):
        o, n = old.get(path), new.get(path)
        if o is None:
            changes.append(("ADDED", path, n or ""))
        elif n is None:
            changes.append(("MISSING", path, o))
        elif o != n:
            changes.append(("TYPE", path, f"{o} -> {n}"))
    return changes


def render(changes: list[tuple[str, str, str]]) -> str:
    order = {"MISSING": 0, "TYPE": 1, "ADDED": 2}
    lines = []
    for kind, path, info in sorted(changes, key=lambda c: (order[c[0]], c[1])):
        lines.append(f"{kind:<8} {path}  ({info})")
    lines.append(f"{len(changes)} differences" if changes else "shapes match")
    return "\n".join(lines)


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    old = {"user": {"id": 1, "name": "A", "tags": [{"k": "x"}]}, "count": 2}
    new = {"user": {"id": 1, "name": "B", "email": "a@b.c", "tags": [{"k": "x", "v": 1}]}, "count": "2"}
    changes = diff_shapes(flatten(old), flatten(new))
    kinds = {(k, p) for k, p, _ in changes}
    assert ("ADDED", "user.email") in kinds, changes
    assert ("ADDED", "user.tags[].v") in kinds, changes
    assert ("TYPE", "count") in kinds, changes
    assert ("MISSING", "user.id") not in kinds, changes
    assert flatten({"a": [1, "x"]}) == {"a[]": "number|string"}
    assert "shapes match" in render(diff_shapes(flatten(old), flatten(old)))
    print("self-test ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("old", nargs="?")
    ap.add_argument("new", nargs="?")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if not args.old or not args.new:
        ap.print_help()
        return 2
    try:
        old_doc = json.loads(Path(args.old).read_text(encoding="utf-8"))
        new_doc = json.loads(Path(args.new).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    changes = diff_shapes(flatten(old_doc), flatten(new_doc))
    if args.json:
        print(json.dumps([{"kind": k, "path": p, "detail": d} for k, p, d in changes], indent=2))
    else:
        print(render(changes))
    return 1 if changes else 0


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
