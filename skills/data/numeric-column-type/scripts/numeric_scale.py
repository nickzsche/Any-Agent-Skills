#!/usr/bin/env python3
"""Decide whether a JSON number should be an integer or a float field.

Usage: python3 numeric_scale.py column_values.txt [--max-int 1e15] [--json] [--self-test]
       (stdin: one value per line)
"""
from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal, InvalidOperation


def classify(values: list[str], max_int: float = 1e15) -> dict:
    parsed: list[Decimal] = []
    bad = 0
    for v in values:
        v = v.strip()
        if not v:
            continue
        try:
            parsed.append(Decimal(v))
        except InvalidOperation:
            bad += 1
    if not parsed:
        return {"count": 0, "unparseable": bad, "type": "empty"}
    has_frac = any(d != d.to_integral_value() for d in parsed)
    max_abs = max(abs(d) for d in parsed)
    exp = 0
    for d in parsed:
        e = int(d.as_tuple().exponent)
        if e < 0:
            exp = max(exp, -e)
    typ = "float" if has_frac else ("integer" if max_abs <= Decimal(str(max_int)) else "big-integer")
    return {"count": len(parsed), "unparseable": bad, "type": typ, "max_scale": exp,
            "min": min(parsed), "max": max(parsed)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("path", nargs="?")
    ap.add_argument("--max-int", type=float, default=1e15, help="largest safe integer, default 1e15")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return _self_test()
    text = open(a.path, encoding="utf-8").read() if a.path else sys.stdin.read()
    r = classify(text.splitlines(), a.max_int)
    if a.json:
        print(json.dumps(r, default=str))
        return 0
    print(f"{r['count']} values | type {r['type']} | max scale {r.get('max_scale', 0)} | unparseable {r['unparseable']}")
    if "min" in r:
        print(f"range {r['min']} .. {r['max']}")
    return 0


def _self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    assert classify(["1", "2", "3"])["type"] == "integer"
    assert classify(["1.5", "2.25", "3"])["type"] == "float" and classify(["1.5", "2.25", "3"])["max_scale"] == 2
    assert classify(["1e20", "5"])["type"] == "big-integer"
    assert classify([])["type"] == "empty"
    assert classify(["abc", "1"])["unparseable"] == 1
    print("numeric scale self-test ok")
    return 0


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
