#!/usr/bin/env python3
"""Diagnose and repair CSV encoding / structure problems.

Usage:
  python3 csv_doctor.py FILE [FILE ...] [--delimiter C] [--fix] [--max-rows N]
                             [--json] [--self-test]

Python 3 stdlib only. Reads whole files (sample with --max-rows for huge ones).
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from pathlib import Path

BOMS = [
    (b"\xef\xbb\xbf", "utf-8-sig"),
    (b"\xff\xfe\x00\x00", "utf-32-le"),
    (b"\x00\x00\xfe\xff", "utf-32-be"),
    (b"\xff\xfe", "utf-16-le"),
    (b"\xfe\xff", "utf-16-be"),
]


def detect_bytes(raw: bytes) -> dict:
    info: dict = {"bom": None, "encoding": None, "confidence": "high", "undecodable": 0}
    for bom, name in BOMS:
        if raw.startswith(bom):
            info["bom"] = name
            try:
                raw.decode(name)
                info["encoding"] = name
                return info
            except UnicodeDecodeError:
                break

    # UTF-16 without BOM shows up as alternating NUL bytes
    if raw[:200].count(b"\x00") > 50:
        info["encoding"] = "utf-16-le (guessed, no BOM)"
        info["confidence"] = "low"
        try:
            raw.decode("utf-16-le")
        except UnicodeDecodeError:
            info["encoding"] = None
            info["confidence"] = "low"
        return info

    try:
        raw.decode("utf-8")
        info["encoding"] = "utf-8"
        return info
    except UnicodeDecodeError:
        return info


def decode(raw: bytes) -> tuple[str, str, int]:
    """Return (text, encoding_name, undecodable_byte_count)."""
    try:
        text = raw.decode("utf-8-sig")
        # report utf-8-sig only when the BOM is really there
        return text, ("utf-8-sig" if raw.startswith(b"\xef\xbb\xbf") else "utf-8"), 0
    except UnicodeDecodeError:
        pass
    for enc in ("cp1252", "latin-1"):
        try:
            return raw.decode(enc), enc, 0
        except UnicodeDecodeError:
            continue
    # last resort: strip undecodable bytes, report how many
    text = raw.decode("utf-8", errors="replace")
    bad = text.count("\ufffd")
    return text, "utf-8 (replacement chars)", bad


def unmojibake(cell: str) -> tuple[str, str]:
    """Try to undo double-encoding. Returns (cell, status) with status in ok/repaired/refused."""
    if not any(ch in cell for ch in "ÃÂâ€ÅÄÆ"):
        return cell, "ok"
    try:
        fixed = cell.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return cell, "refused"
    if fixed == cell:
        return cell, "ok"
    # refuse if the "repair" introduced control characters or lost text
    if any(ord(c) < 32 and c not in "\t\n\r" for c in fixed):
        return cell, "refused"
    return fixed, "repaired"


def sniff_delimiter(text: str, forced: str | None) -> str:
    if forced:
        return forced
    head = "\n".join(text.splitlines()[:20])
    try:
        return csv.Sniffer().sniff(head, delimiters=",;\t|").delimiter
    except csv.Error:
        return ","


def analyse(path: Path, forced_delim: str | None, max_rows: int | None) -> dict:
    raw = path.read_bytes()
    if max_rows:
        raw = raw[: max_rows * 200]  # rough cap, keeps memory bounded on huge files
    byte_info = detect_bytes(raw)
    text, used_enc, undecodable = decode(raw)
    delim = sniff_delimiter(text, forced_delim)

    rows = list(csv.reader(io.StringIO(text), delimiter=delim))
    rows = [r for r in rows if any(c.strip() for c in r)]
    width = len(rows[0]) if rows else 0

    ragged = []
    mojibake = {"repaired": 0, "refused": 0, "samples": []}
    fixed_rows = []
    for idx, row in enumerate(rows):
        if len(row) != width:
            ragged.append({"line": idx + 1, "fields": len(row)})
        out_row = []
        for cell in row:
            fixed, status = unmojibake(cell)
            out_row.append(fixed)
            if status == "repaired":
                mojibake["repaired"] += 1
                if len(mojibake["samples"]) < 3:
                    mojibake["samples"].append({"from": cell, "to": fixed})
            elif status == "refused":
                mojibake["refused"] += 1
        fixed_rows.append(out_row)

    if undecodable:
        verdict = "BROKEN"
    elif ragged or mojibake["refused"]:
        verdict = "BROKEN" if ragged else "FIXABLE"
    elif mojibake["repaired"] or used_enc not in ("utf-8", "utf-8-sig"):
        verdict = "FIXABLE"
    else:
        verdict = "OK"

    return {
        "file": str(path),
        "encoding": used_enc,
        "utf8_valid": byte_info["encoding"] == "utf-8",
        "bom": byte_info["bom"],
        "confidence": byte_info["confidence"],
        "undecodable": undecodable,
        "delimiter": delim,
        "columns": width,
        "rows": max(len(rows) - 1, 0),
        "ragged": ragged,
        "mojibake": mojibake,
        "verdict": verdict,
        "_fixed_rows": fixed_rows,
    }


def write_fixed(path: Path, report: dict) -> Path:
    out_path = path.with_suffix(".fixed.csv")
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=report["delimiter"], lineterminator="\n")
    writer.writerows(report["_fixed_rows"])
    out_path.write_bytes(buf.getvalue().encode("utf-8"))
    return out_path


def render(rep: dict) -> str:
    lines = [rep["file"]]
    lines.append(f"  encoding      : {rep['encoding']}"
                 + ("" if rep["utf8_valid"] else " (not valid UTF-8)")
                 + (f", bom={rep['bom']}" if rep["bom"] else "")
                 + ("" if rep["confidence"] == "high" else ", low-confidence, verify a sample row"))
    m = rep["mojibake"]
    if m["repaired"] or m["refused"]:
        sample = ", ".join(f"{s['from']!r} -> {s['to']!r}" for s in m["samples"])
        lines.append(f"  mojibake      : {m['repaired']} repaired, {m['refused']} refused  {sample}")
    lines.append(f"  delimiter     : {rep['delimiter']!r}  columns: {rep['columns']}  rows: {rep['rows']}")
    if rep["ragged"]:
        lines.append("  ragged rows   : " + ", ".join(
            f"line {r['line']} ({r['fields']} fields)" for r in rep["ragged"][:10]))
    lines.append(f"  verdict       : {rep['verdict']}")
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="*")
    ap.add_argument("--delimiter")
    ap.add_argument("--fix", action="store_true")
    ap.add_argument("--max-rows", type=int)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    if args.self_test:
        return self_test()
    if not args.files:
        ap.error("give at least one CSV file")

    worst = 0
    out = []
    for f in args.files:
        rep = analyse(Path(f), args.delimiter, args.max_rows)
        if args.fix:
            written = write_fixed(Path(f), rep)
            print(f"wrote {written} (UTF-8, no BOM, LF)")
        out.append(rep)
        if rep["verdict"] == "BROKEN":
            worst = 1
    if args.json:
        print(json.dumps([{k: v for k, v in r.items() if k != "_fixed_rows"} for r in out], indent=2))
    else:
        print("\n".join(render(r) for r in out))
    return worst


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    import tempfile

    with tempfile.TemporaryDirectory() as td:
        td = Path(td)

        # clean UTF-8 file
        clean = td / "clean.csv"
        clean.write_bytes("id,name\n1,ürün\n2,schön\n".encode("utf-8"))
        rep = analyse(clean, None, None)
        assert rep["verdict"] == "OK", rep
        assert rep["columns"] == 2 and rep["rows"] == 2, rep

        # cp1252 file with one double-encoded cell and no ragged rows
        messy = td / "messy.csv"
        raw = ("id,ad\n1,ürün\n2," + "Ã¼rÃ¼n" + "\n3,tamam\n").encode("cp1252")
        messy.write_bytes(raw)
        rep = analyse(messy, None, None)
        assert rep["encoding"] == "cp1252", rep
        assert rep["utf8_valid"] is False
        assert rep["mojibake"]["repaired"] == 1, rep["mojibake"]
        assert rep["mojibake"]["samples"][0]["to"] == "ürün", rep["mojibake"]
        assert rep["verdict"] == "FIXABLE", rep

        fixed = write_fixed(messy, rep)
        rep2 = analyse(fixed, None, None)
        assert rep2["encoding"] == "utf-8", rep2  # write_fixed writes no BOM
        assert rep2["verdict"] == "OK", rep2
        assert "ürün" in fixed.read_bytes().decode("utf-8")

        # ragged rows
        ragged = td / "ragged.csv"
        ragged.write_bytes(b"a,b,c\n1,2,3\n4,5\n6,7,8,9\n")
        rep = analyse(ragged, None, None)
        assert [r["line"] for r in rep["ragged"]] == [3, 4], rep["ragged"]
        assert rep["verdict"] == "BROKEN", rep

        # BOM must be stripped, not counted as a column
        bom = td / "bom.csv"
        bom.write_bytes(b"\xef\xbb\xbfa,b\n1,2\n")
        rep = analyse(bom, None, None)
        assert rep["columns"] == 2, rep
        assert rep["bom"] == "utf-8-sig"
        assert rep["encoding"] == "utf-8-sig", rep

        # semicolon delimiter sniffing
        semi = td / "semi.csv"
        semi.write_bytes(b"a;b;c\n1;2;3\n4;5;6\n")
        rep = analyse(semi, None, None)
        assert rep["delimiter"] == ";", rep
        assert rep["columns"] == 3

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
