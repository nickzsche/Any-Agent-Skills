#!/usr/bin/env python3
"""Structural diff of two SQLite databases.

Usage:
  python3 schema_diff.py OLD.db NEW.db [--quiet]
  python3 schema_diff.py --self-test

Reads sqlite_master + PRAGMA table_info only; never writes to either file.
"""
from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path


def connect(path: str) -> sqlite3.Connection:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"{path} does not exist")
    con = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    con.execute("SELECT count(*) FROM sqlite_master").fetchone()  # forces the "not a database" error
    return con


def snapshot(path: str) -> dict:
    con = connect(path)
    try:
        tables = {}
        for (name,) in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        ):
            cols = {}
            for cid, cname, ctype, notnull, dflt, pk in con.execute(f'PRAGMA table_info("{name}")'):
                cols[cname] = {"type": (ctype or "").upper(), "notnull": bool(notnull),
                               "default": dflt, "pk": bool(pk)}
            tables[name] = cols
        indexes = {row[0] for row in con.execute(
            "SELECT name FROM sqlite_master WHERE type='index' AND name NOT LIKE 'sqlite_%'")}
        return {"tables": tables, "indexes": indexes}
    finally:
        con.close()


def diff(old_path: str, new_path: str) -> list[str]:
    old, new = snapshot(old_path), snapshot(new_path)
    changes: list[str] = []

    for t in sorted(set(new["tables"]) - set(old["tables"])):
        changes.append(f"+ table  {t}")
    for t in sorted(set(old["tables"]) - set(new["tables"])):
        changes.append(f"- table  {t}")
    for t in sorted(set(old["tables"]) & set(new["tables"])):
        oc, nc = old["tables"][t], new["tables"][t]
        for c in sorted(set(nc) - set(oc)):
            d = nc[c]
            spec = d["type"] + (" NOT NULL" if d["notnull"] else "") + (
                f" DEFAULT {d['default']}" if d["default"] is not None else "")
            changes.append(f"+ column {t}.{c} ({spec})")
        for c in sorted(set(oc) - set(nc)):
            changes.append(f"- column {t}.{c}")
        for c in sorted(set(oc) & set(nc)):
            o, n = oc[c], nc[c]
            if o["type"] != n["type"]:
                changes.append(f"~ {t}.{c}  {o['type']} -> {n['type']}")
            if o["notnull"] != n["notnull"]:
                changes.append(f"~ {t}.{c}  notnull {o['notnull']} -> {n['notnull']}")
            if o["default"] != n["default"]:
                changes.append(f"~ {t}.{c}  default {o['default']} -> {n['default']}")

    for i in sorted(new["indexes"] - old["indexes"]):
        changes.append(f"+ index  {i}")
    for i in sorted(old["indexes"] - new["indexes"]):
        changes.append(f"- index  {i}")
    return changes


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("old", nargs="?")
    ap.add_argument("new", nargs="?")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    if args.self_test:
        return self_test()
    if not args.old or not args.new:
        ap.error("give OLD.db and NEW.db")

    try:
        changes = diff(args.old, args.new)
    except (FileNotFoundError, sqlite3.DatabaseError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if not args.quiet:
        print(f"{Path(args.old).name} -> {Path(args.new).name}")
    if changes:
        print("\n".join("  " + c for c in changes))
        print(f"{len(changes)} changes")
        return 1
    print("no schema differences")
    return 0


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    import tempfile

    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        v1, v2, junk = td / "v1.db", td / "v2.db", td / "junk.db"
        a = sqlite3.connect(v1)
        a.executescript(
            "CREATE TABLE orders (id INTEGER PRIMARY KEY, status TEXT, total INTEGER);"
            "CREATE INDEX idx_orders_user ON orders(status);"
            "CREATE TABLE users (id INTEGER PRIMARY KEY, email TEXT NOT NULL);"
        )
        a.commit()
        a.close()

        b = sqlite3.connect(v2)
        b.executescript(
            "CREATE TABLE orders (id INTEGER PRIMARY KEY, status TEXT NOT NULL, total INTEGER);"
            "CREATE TABLE users (id INTEGER PRIMARY KEY, email TEXT NOT NULL);"
            "CREATE TABLE invoices (id INTEGER PRIMARY KEY, total_cents INTEGER NOT NULL DEFAULT 0);"
            "CREATE INDEX idx_invoices_customer ON invoices(id);"
        )
        b.commit()
        b.close()
        junk.write_text("this is not a database", encoding="utf-8")

        changes = diff(str(v1), str(v2))
        assert "+ table  invoices" in changes, changes
        assert "+ index  idx_invoices_customer" in changes, changes
        assert "- index  idx_orders_user" in changes, changes
        assert any(c.startswith("~ orders.status") for c in changes), changes
        assert not diff(str(v2), str(v2))

        try:
            snapshot(str(junk))
        except sqlite3.DatabaseError:
            pass
        else:
            raise AssertionError("junk file should raise DatabaseError")
        try:
            snapshot(str(td / "missing.db"))
        except FileNotFoundError:
            pass
        else:
            raise AssertionError("missing file should raise FileNotFoundError")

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
