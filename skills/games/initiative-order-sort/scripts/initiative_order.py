#!/usr/bin/env python3
"""Sort tabletop RPG combatants into initiative order with tie-breaking.

Usage:
  python3 initiative_order.py --combatants "Orc:+1,Kobold:+3,Wizard:+2,Fighter:+1"
  python3 initiative_order.py --self-test

Ties are broken by the modifier (higher first), then by name. Exit 0 always for valid input,
2 on bad input.
"""
from __future__ import annotations

import argparse
import sys


def parse(spec: str) -> list[tuple[str, int]]:
    out = []
    for item in spec.split(","):
        item = item.strip()
        if not item:
            continue
        if ":" not in item:
            raise ValueError(f"missing modifier: {item} (expected Name:+N)")
        name, _, mod = item.rpartition(":")
        try:
            out.append((name.strip(), int(mod)))
        except ValueError as e:
            raise ValueError(f"bad modifier in {item!r}") from e
    if not out:
        raise ValueError("no combatants given")
    return out


def order(combatants: list[tuple[str, int]], rolls: list[int] | None = None) -> list[tuple[str, int, int, int]]:
    """Return (name, d20, mod, total) sorted by total desc, mod desc, name asc."""
    rs = rolls if rolls is not None else [10 + i % 11 for i in range(len(combatants))]
    rows = [(n, r, m, r + m) for (n, m), r in zip(combatants, rs)]
    rows.sort(key=lambda t: (-t[3], -t[2], t[0]))
    return rows


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--combatants", help="Name:+mod,Name:+mod,...")
    ap.add_argument("--rolls", help="comma-separated d20 results in the same order")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if not args.combatants:
        ap.error("--combatants is required")
    try:
        cs = parse(args.combatants)
        rolls = [int(x) for x in args.rolls.split(",")] if args.rolls else None
        if rolls is not None and len(rolls) != len(cs):
            raise ValueError(f"{len(rolls)} rolls for {len(cs)} combatants")
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    for name, d, m, total in order(cs, rolls):
        print(f"{total:>3}  {name:<16} d20={d:<2} mod={m:+d}")
    return 0


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    cs = [("Orc", 1), ("Kobold", 3), ("Wizard", 2), ("Fighter", 1)]
    rows = order(cs, [12, 10, 11, 12])
    assert [r[3] for r in rows] == [13, 13, 13, 13], rows
    # All tie at 13: higher mod first (Kobold +3, Wizard +2), then +1 pair alphabetically.
    assert rows[0] == ("Kobold", 10, 3, 13), rows
    assert rows[1] == ("Wizard", 11, 2, 13), rows
    assert [r[0] for r in rows[2:]] == ["Fighter", "Orc"], rows
    assert [r[3] for r in order(cs, [20, 1, 1, 1])] == [21, 4, 3, 2]
    # Parse errors
    for bad in ("Orc", "Orc:x", ""):
        try:
            parse(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {bad!r}")
    print("self-test OK")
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
