#!/usr/bin/env python3
"""Validate JSON Lines files and report parse errors and key coverage.

Usage:
  python3 jsonl_check.py data.jsonl [--require id,email]
  python3 jsonl_check.py --self-test
Exit 1 on parse errors or missing required keys.
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from collections import Counter
from pathlib import Path


def check(text: str, require: list[str]) -> dict:
    errors: list[str] = []
    counts: Counter = Counter()
    lines = 0
    parsed = 0
    for n, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            errors.append(f"line {n}: blank line")
            continue
        lines += 1
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as e:
            errors.append(f"line {n}: {e.msg} (col {e.colno})")
            continue
        if not isinstance(obj, dict):
            errors.append(f"line {n}: expected object, got {type(obj).__name__}")
            continue
        parsed += 1
        for k in obj:
            counts[k] += 1
    missing = [r for r in require if counts.get(r, 0) < parsed]
    return {"lines": lines, "valid": parsed, "errors": errors, "keys": dict(counts), "missing": missing}


def selftest() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    text = '{"id":1,"a":true}\n{"id":2,\n{"id":3,"a":false,"b":null}\n'
    res = check(text, ["id", "a"])
    assert res["lines"] == 3 and res["valid"] == 2, res
    assert any("line 2" in e for e in res["errors"]), res
    assert res["keys"] == {"id": 2, "a": 2, "b": 1}, res
    assert res["missing"] == [] and res["errors"]
    res2 = check('{"id":1}\n{"id":2,"a":3}\n', ["id", "a"])
    assert res2["missing"] == ["a"], res2
    res3 = check("[1,2]\n", [])
    assert res3["errors"] and res3["valid"] == 0
    res4 = check('{"id":1}\n\n{"id":2}\n', [])
    assert any("blank" in e for e in res4["errors"])
    print("self-test ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("path", nargs="?")
    ap.add_argument("--require", default="")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return selftest()
    if not a.path:
        ap.error("path required")
    require = [r.strip() for r in a.require.split(",") if r.strip()]
    text = Path(a.path).read_text(encoding="utf-8")
    res = check(text, require)
    print(f"lines            {res['lines']}")
    print(f"valid            {res['valid']}")
    print(f"errors           {len(res['errors'])}")
    for e in res["errors"]:
        print(f"  {e}")
    if res["keys"]:
        print(f"keys ({len(res['keys'])})         {', '.join(sorted(res['keys']))}")
        for k in sorted(res["keys"]):
            print(f"  {k:<16} {res['keys'][k]}/{res['valid']}")
    if res["missing"]:
        print(f"missing required {', '.join(res['missing'])}")
    return 1 if res["errors"] or res["missing"] else 0


def _file_error(e: OSError, out=None) -> int:
    """One line `error: <file>: <reason>`; return exit code 2."""
    import sys
    print(f"error: {getattr(e, 'filename', None) or e}: {e.strerror or e}",
          file=out if out is not None else sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except OSError as e:
        raise SystemExit(_file_error(e))
