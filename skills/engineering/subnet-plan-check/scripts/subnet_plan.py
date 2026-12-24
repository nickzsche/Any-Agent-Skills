#!/usr/bin/env python3
"""Validate an IP address plan (CSV of name,cidr) for overlaps and duplicates.

Usage:
  python3 subnet_plan.py plan.csv [--allow-overlap] [--json]
  python3 subnet_plan.py --self-test

Stdlib only (ipaddress). IPv4 and IPv6 both parse; usable counts are IPv4 convention.
"""
from __future__ import annotations

import argparse
import csv
import io
import ipaddress
import json
import sys
from pathlib import Path


def load(text: str) -> list[dict]:
    reader = csv.DictReader(
        io.StringIO("\n".join(l for l in text.splitlines() if l.strip() and not l.startswith("#")))
    )
    if not reader.fieldnames or "cidr" not in {f.strip().lower() for f in reader.fieldnames}:
        raise ValueError("CSV must have a 'cidr' column")
    rows = []
    for i, raw in enumerate(reader, 1):
        row = {(k or "").strip().lower(): (v or "").strip() for k, v in raw.items()}
        try:
            net = ipaddress.ip_network(row["cidr"], strict=True)
        except ValueError as exc:
            raise ValueError(f"row {i}: bad CIDR {row['cidr']!r} ({exc})") from exc
        rows.append({"name": row.get("name") or f"net{i}", "cidr": row["cidr"], "net": net,
                     "extra": {k: v for k, v in row.items() if k not in ("name", "cidr")}})
    if not rows:
        raise ValueError("no subnets in plan")
    return rows


def usable(net) -> int:
    if net.version == 4:
        return max(net.num_addresses - 2, 0)
    return net.num_addresses


def check(rows: list[dict]) -> tuple[list[dict], list[str]]:
    table = []
    for r in rows:
        net = r["net"]
        first = net.network_address + 1 if net.num_addresses > 2 else net.network_address
        last = net.broadcast_address - 1 if net.num_addresses > 2 else net.broadcast_address
        table.append({
            "name": r["name"], "cidr": r["cidr"], "version": net.version,
            "prefix": net.prefixlen, "usable": usable(net),
            "first": str(first), "last": str(last),
            **{k: v for k, v in r["extra"].items() if k},
        })
    conflicts: list[str] = []
    for i, a in enumerate(rows):
        for b in rows[i + 1:]:
            if a["net"].version != b["net"].version:
                continue
            if a["net"] == b["net"]:
                conflicts.append(
                    f"DUPLICATE  {a['name']} {a['cidr']} and {b['name']} {b['cidr']}")
            elif a["net"].overlaps(b["net"]):
                conflicts.append(
                    f"OVERLAP    {a['name']} {a['cidr']} and {b['name']} {b['cidr']}")
    return table, conflicts


def render(table: list[dict], conflicts: list[str]) -> str:
    width = max([len("name")] + [len(r["name"]) for r in table] + [12])
    lines = [f"{'name':<{width}}  {'cidr':<18} {'usable':>7}  {'first':<16} {'last':<16} extra"]
    for r in table:
        extra = " ".join(f"{k}={v}" for k, v in r.items()
                         if k not in ("name", "cidr", "usable", "first", "last", "version", "prefix"))
        lines.append(f"{r['name']:<{width}}  {r['cidr']:<18} {r['usable']:>7}  "
                     f"{r['first']:<16} {r['last']:<16} {extra}".rstrip())
    if conflicts:
        lines.append("")
        lines.append("CONFLICTS")
        lines += [f"  {c}" for c in conflicts]
    total_usable = sum(r["usable"] for r in table)
    lines.append(f"{len(table)} subnets, {total_usable} usable addresses, {len(conflicts)} conflicts")
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("plan", nargs="?")
    ap.add_argument("--allow-overlap", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    if args.self_test:
        return self_test()
    if not args.plan:
        ap.error("give a plan CSV")

    try:
        rows = load(Path(args.plan).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    table, conflicts = check(rows)
    if args.json:
        print(json.dumps({"subnets": table, "conflicts": conflicts}, indent=2))
    else:
        print(render(table, conflicts))
    if conflicts and not args.allow_overlap:
        return 1
    return 0


SAMPLE = """name,cidr,vlan
office-lan,10.0.1.0/24,10
office-voice,10.0.1.128/25,20
lab,10.0.2.0/24,30
lab-b,10.0.2.0/24,30
"""

CLEAN = """name,cidr,vlan
office-lan,10.0.1.0/24,10
office-voice,10.0.3.0/25,20
lab,10.0.2.0/24,30
"""


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    rows = load(SAMPLE)
    table, conflicts = check(rows)
    assert len(rows) == 4
    assert len(conflicts) == 2, conflicts
    assert any(c.startswith("OVERLAP") and "office-voice" in c for c in conflicts), conflicts
    assert any(c.startswith("DUPLICATE") and "lab-b" in c for c in conflicts), conflicts

    by_name = {r["name"]: r for r in table}
    assert by_name["office-lan"]["usable"] == 254, by_name["office-lan"]
    assert by_name["office-voice"]["usable"] == 126, by_name["office-voice"]
    assert by_name["office-lan"]["first"] == "10.0.1.1"
    assert by_name["office-lan"]["last"] == "10.0.1.254"

    clean_rows = load(CLEAN)
    _, clean_conflicts = check(clean_rows)
    assert clean_conflicts == [], clean_conflicts
    assert sum(r["usable"] for r in (check(clean_rows)[0])) == 254 + 126 + 254

    # IPv6 works, and v4/v6 never collide
    mixed = load("name,cidr\nv4,10.9.0.0/24\nv6,2001:db8::/48\n")
    m_table, m_conflicts = check(mixed)
    assert m_conflicts == []
    assert m_table[1]["usable"] == 2 ** 80, m_table[1]

    # malformed input raises with row context
    for bad in ("name,cidr\nx,10.0.0.0/33\n", "name,cidr\nx,10.0.0.5/24\n", "name,other\nx,1\n"):
        try:
            load(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"{bad!r} should have failed")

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
