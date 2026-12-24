#!/usr/bin/env python3
"""List the largest tables in a SQLite database file and estimate bloat via unused pages.

Usage:
  python3 sqlite_bloat.py app.db [--top 10] [--json]
  python3 sqlite_bloat.py --self-test

Table sizes are summed from dbstat (if the build supports it) or from
rowid ranges; freelist pages are reported as reclaimable with VACUUM.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys


def analyse(path: str, top: int) -> dict:
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    cur = con.cursor()
    page_size = cur.execute("pragma page_size").fetchone()[0]
    page_count = cur.execute("pragma page_count").fetchone()[0]
    freelist = cur.execute("pragma freelist_count").fetchone()[0]
    tables = []
    try:
        rows = cur.execute("select name, sum(pgsize) from dbstat group by name order by 2 desc").fetchall()
        for name, size in rows:
            tables.append({"name": name, "bytes": size})
    except sqlite3.OperationalError:
        for (name,) in cur.execute("select name from sqlite_master where type='table' and name not like 'sqlite_%'"):
            n = cur.execute(f'select count(*) from "{name}"').fetchone()[0]
            tables.append({"name": name, "rows": n})
    con.close()
    return {"page_size": page_size, "page_count": page_count,
            "file_bytes": page_size * page_count, "freelist_pages": freelist,
            "reclaimable_bytes": freelist * page_size,
            "tables": tables[:top]}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("db", nargs="?")
    ap.add_argument("--top", type=int, default=10)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if args.self_test:
        import os
        import tempfile
        fd, p = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        con = sqlite3.connect(p)
        con.execute("pragma page_size=512")
        con.execute("create table big (x text)")
        con.execute("create table small (x text)")
        con.executemany("insert into big values (?)", [("a" * 400,)] * 200)
        con.execute("insert into small values ('b')")
        con.commit()
        con.execute("delete from big where rowid % 2 = 0")
        con.commit()
        con.close()
        r = analyse(p, 5)
        names = [t["name"] for t in r["tables"]]
        assert names[0] == "big" and "small" in names, names
        assert r["freelist_pages"] > 0 and r["reclaimable_bytes"] == r["freelist_pages"] * 512, r
        os.unlink(p)
        print("self-test ok")
        return 0

    if not args.db:
        ap.error("db path required")
    try:
        r = analyse(args.db, args.top)
    except sqlite3.Error as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(r, indent=2))
        return 0
    print(f"File {r['file_bytes']:,} B  pages {r['page_count']} x {r['page_size']}  "
          f"free {r['reclaimable_bytes']:,} B (VACUUM reclaims)")
    for t in r["tables"]:
        size = f"{t['bytes']:,} B" if "bytes" in t else f"{t['rows']} rows"
        print(f"  {t['name']:<32}{size:>16}")
    return 0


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
