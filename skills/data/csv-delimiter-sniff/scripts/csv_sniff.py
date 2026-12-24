#!/usr/bin/env python3
"""Detect the delimiter, quote char and encoding of a CSV file, or explain why parsing fails.

Usage:
  python3 csv_sniff.py --file data.csv [--json]
  python3 csv_sniff.py --self-test
"""
from __future__ import annotations

import argparse
import csv
import json
import io
import re
from pathlib import Path

CANDIDATES = [",", ";", "\t", "|"]


def _decode(raw: bytes) -> tuple[str, str]:
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw.decode("utf-8-sig"), "utf-8-sig"
    for enc in ("utf-8", "cp1252", "latin-1"):
        try:
            return raw.decode(enc), enc
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1", errors="replace"), "latin-1"


def sniff(text: str) -> dict:
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if not lines:
        raise ValueError("file has no non-empty lines")
    sample = lines[: min(20, len(lines))]
    best = None
    for d in CANDIDATES:
        counts = [ln.count(d) for ln in sample]
        if min(counts) == 0:
            continue
        rows = list(csv.reader(io.StringIO("\n".join(sample)), delimiter=d))
        widths = {len(r) for r in rows}
        score = (min(counts), -len(widths))
        if best is None or score > best[0]:
            best = (score, d, len(widths) == 1)
    if best is None:
        raise ValueError("no delimiter found: file may be single-column or fixed-width")
    delim = best[1]
    # quote char: the one that actually wraps fields in the sample, not just any occurrence
    quote = '"' if any(re.search(rf'["\'].*{re.escape(delim)}.*["\']', ln) for ln in sample) else "'"
    if quote == "'" and not any("'" in ln for ln in sample):
        quote = '"'
    rows = list(csv.reader(io.StringIO("\n".join(lines)), delimiter=delim, quotechar=quote))
    header = rows[0]
    width = len(header)
    ragged = [i + 1 for i, r in enumerate(rows) if len(r) != width]
    return {
        "delimiter": {"\t": "TAB"}.get(delim, delim),
        "quote": quote,
        "columns": width,
        "rows": len(rows) - 1,
        "header": header,
        "ragged_rows": ragged[:10],
        "ragged_count": len(ragged),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--file")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if a.self_test:
        semi = "a;b;c\n1;2;3\n4;5;6\n"
        r = sniff(semi)
        assert r["delimiter"] == ";" and r["columns"] == 3 and r["rows"] == 2, r
        tab = "x\ty\n1\t2\n"
        assert sniff(tab)["delimiter"] == "TAB", sniff(tab)
        # a quoted field containing the delimiter must not inflate the column count
        quoted = sniff('a;b;c\n1;"x;y";2\n')
        assert quoted["columns"] == 3 and quoted["quote"] == '"' and quoted["ragged_count"] == 0, quoted
        assert _decode(b"a;b\n") [1] == "utf-8" and _decode(b"\xef\xbb\xbfa;b\n")[1] == "utf-8-sig"
        ragged = sniff("a,b,c\n1,2\n")
        assert ragged["ragged_rows"] == [2] and ragged["ragged_count"] == 1, ragged  # 1-based, header is row 1
        try:
            sniff("just one column\nno delimiter here\n")
            raise AssertionError("expected ValueError")
        except ValueError:
            pass
        print("self-test ok")
        return 0

    if not a.file:
        ap.error("pass --file")
    raw = Path(a.file).read_bytes()
    text, enc = _decode(raw)
    try:
        res = sniff(text)
    except ValueError as e:
        print(f"error: {e}")
        return 2
    res["encoding"] = enc
    if a.json:
        print(json.dumps(res, indent=2))
        return 0
    print(f"encoding       {enc}")
    print(f"delimiter      {res['delimiter']}")
    print(f"quote          {res['quote']}")
    print(f"columns        {res['columns']}")
    print(f"data rows      {res['rows']}")
    print(f"header         {', '.join(res['header'])}")
    if res["ragged_count"]:
        print(f"ragged rows    {res['ragged_count']} (first: {res['ragged_rows']})")
    else:
        print("ragged rows    none")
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
