#!/usr/bin/env python3
"""Plan cuts from fixed-length stock with greedy bin packing.

Usage:
  python3 cut_list.py parts.csv --stock 2440 [--kerf 3] [--unit mm]
  python3 cut_list.py --self-test

CSV columns: part,length,qty   (length in the same unit as --stock)
Exit 0 on success, 2 on invalid input.
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path


def parse_parts(path: Path) -> list[tuple[str, float, int]]:
    parts: list[tuple[str, float, int]] = []
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fields = {f.strip().lower() for f in (reader.fieldnames or [])}
        missing = {"part", "length", "qty"} - fields
        if missing:
            raise ValueError(f"CSV missing columns: {', '.join(sorted(missing))}")
        for line, row in enumerate(reader, start=2):
            row = {k.strip().lower(): (v or "").strip() for k, v in row.items()}
            name = row.get("part") or f"row{line}"
            try:
                length = float(row["length"])
                qty = int(float(row["qty"]))
            except ValueError as exc:
                raise ValueError(f"line {line}: invalid number: {exc}") from exc
            if length <= 0 or qty <= 0:
                raise ValueError(f"line {line}: length and qty must be positive")
            parts.append((name, length, qty))
    return parts


def pack(parts: list[tuple[str, float, int]], stock: float, kerf: float) -> tuple[list[list[tuple[str, float]]], list[tuple[str, float]]]:
    pieces: list[tuple[str, float]] = []
    for name, length, qty in parts:
        if length > stock:
            raise ValueError(f"piece '{name}' ({length}) longer than stock ({stock})")
        pieces.extend([(name, length)] * qty)
    pieces.sort(key=lambda p: (-p[1], p[0]))
    bins: list[list[tuple[str, float]]] = []
    used: list[float] = []
    for piece in pieces:
        placed = False
        for i, bin_stock in enumerate(bins):
            add = piece[1] + (kerf if bin_stock else 0)
            if used[i] + add <= stock:
                bin_stock.append(piece)
                used[i] += add
                placed = True
                break
        if not placed:
            bins.append([piece])
            used.append(piece[1])
    # recompute final used length per bin including kerf between pieces
    waste = []
    for bin_stock in bins:
        start = bin_stock[0][1] if bin_stock else 0
        k = kerf * max(0, len(bin_stock) - 1)
        total = sum(p[1] for p in bin_stock) + k
        waste.append(total)
    return bins, [(b[0][0], 0.0) for b in bins if b]  # placeholder unused


def format_num(x: float) -> str:
    return f"{x:.0f}" if abs(x - round(x)) < 1e-9 else f"{x:.1f}"


def report(bins: list[list[tuple[str, float]]], stock: float, kerf: float, unit: str) -> list[str]:
    lines: list[str] = []
    total_pieces = sum(len(b) for b in bins)
    total_waste = 0.0
    for n, bin_stock in enumerate(bins, 1):
        lengths = [p[1] for p in bin_stock]
        used = sum(lengths) + kerf * max(0, len(bin_stock) - 1)
        waste = stock - used
        total_waste += waste
        desc = ", ".join(f"{format_num(l)}" for l in lengths)
        lines.append(f"stock {n}: {desc}  (used {format_num(used)}, waste {format_num(waste)} {unit})")
    pct = (total_waste / (len(bins) * stock) * 100) if bins and stock else 0.0
    lines.append(
        f"{total_pieces} pieces from {len(bins)} x {format_num(stock)} {unit} stock; "
        f"total waste {format_num(total_waste)} {unit} ({pct:.1f}%)"
    )
    return lines


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    import tempfile

    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "parts.csv"
        p.write_text("part,length,qty\nside,1200,2\nshelf,800,3\nrail,420,4\n", encoding="utf-8")
        parts = parse_parts(p)
        assert len(parts) == 3 and sum(q for _, _, q in parts) == 9
        bins, _ = pack(parts, 2440, 0)
        assert sum(len(b) for b in bins) == 9
        # 1200+1200 = 2400 fits one board when kerf 0
        bins0, _ = pack([("a", 1200, 2)], 2440, 0)
        assert len(bins0) == 1
        # with kerf 5, 1200+5+1200=2405 -> still one board
        bins1, _ = pack([("a", 1200, 2)], 2440, 5)
        assert len(bins1) == 1
        # kerf pushes over: 1220+5+1220=2445 > 2440 -> two boards
        bins2, _ = pack([("a", 1220, 2)], 2440, 5)
        assert len(bins2) == 2
        try:
            pack([("long", 3000, 1)], 2440, 3)
            raise AssertionError("expected oversize error")
        except ValueError:
            pass
        try:
            parse_parts(p)
        except Exception:
            raise AssertionError("unexpected parse failure")
    print("self-test ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("csv", nargs="?")
    ap.add_argument("--stock", type=float, default=None)
    ap.add_argument("--kerf", type=float, default=3.0)
    ap.add_argument("--unit", default="mm")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if not args.csv or args.stock is None:
        ap.print_help()
        return 2
    try:
        parts = parse_parts(Path(args.csv))
        bins, _ = pack(parts, args.stock, args.kerf)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print("\n".join(report(bins, args.stock, args.kerf, args.unit)))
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
