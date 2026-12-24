#!/usr/bin/env python3
"""Find firewall rules that are fully shadowed by an earlier rule.

Input CSV: header `action,proto,src,dst,port` (port = single number or range
`8000-8080`; use `*` for any). Rules are evaluated top-down, first match wins.

Usage: python3 rule_shadow.py --csv examples/rules.csv [--json]
"""
from __future__ import annotations

import argparse
import csv
import ipaddress
import json


def parse_port(p: str) -> tuple[int, int]:
    p = p.strip()
    if p == "*":
        return 0, 65535
    if "-" in p:
        lo, hi = p.split("-", 1)
        return int(lo), int(hi)
    v = int(p)
    return v, v


def parse_net(p: str) -> ipaddress._BaseNetwork:
    p = p.strip()
    if p == "*":
        return ipaddress.ip_network("0.0.0.0/0")
    if "/" not in p and ":" not in p:
        p += "/32"
    return ipaddress.ip_network(p, strict=False)


class Rule:
    def __init__(self, line: int, row: dict):
        self.line = line
        self.action = row["action"].strip().lower()
        self.proto = row["proto"].strip().lower()
        self.src = parse_net(row["src"])
        self.dst = parse_net(row["dst"])
        self.port = parse_port(row["port"])

    def covers(self, other: "Rule") -> bool:
        """True if every packet matching `other` also matches self."""
        if self.proto != "*" and self.proto != other.proto:
            return False
        if self.src.version != other.src.version or self.dst.version != other.dst.version:
            return False
        if not (other.src.subnet_of(self.src) and other.dst.subnet_of(self.dst)):
            return False
        return self.port[0] <= other.port[0] and other.port[1] <= self.port[1]


def analyse(rows: list[dict]) -> list[dict]:
    rules = [Rule(i + 2, r) for i, r in enumerate(rows)]  # +2: header is line 1
    out = []
    for i, r in enumerate(rules):
        for earlier in rules[:i]:
            if earlier.covers(r) and earlier.action != r.action:
                out.append({"line": r.line, "shadowed_by": earlier.line, "action": r.action, "earlier_action": earlier.action})
                break
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    with open(a.csv, newline="") as f:
        rows = list(csv.DictReader(f))
    try:
        out = analyse(rows)
    except (KeyError, ValueError) as e:
        raise SystemExit(f"bad input: {e}")
    if a.json:
        print(json.dumps(out, indent=2))
        return 0
    print(f"{len(rows)} rules checked")
    if not out:
        print("no shadowed rules")
        return 0
    for s in out:
        print(f"line {s['line']} ({s['action']}) never matches: shadowed by line {s['shadowed_by']} ({s['earlier_action']})")
    return 1


def _self_test() -> None:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    rows = [
        dict(action="allow", proto="tcp", src="10.0.0.0/8", dst="*", port="443"),
        dict(action="deny", proto="tcp", src="10.1.0.0/16", dst="*", port="443"),      # shadowed by line 2
        dict(action="deny", proto="tcp", src="10.0.0.0/8", dst="*", port="8443"),      # different port, fine
        dict(action="deny", proto="udp", src="10.0.0.0/8", dst="*", port="443"),       # different proto, fine
        dict(action="allow", proto="*", src="10.2.5.7", dst="192.168.0.0/16", port="8000-8080"),
        dict(action="deny", proto="tcp", src="10.2.5.7/32", dst="192.168.1.0/24", port="8043"),  # shadowed by line 6
        dict(action="allow", proto="tcp", src="10.3.0.0/16", dst="*", port="22"),
    ]
    out = analyse(rows)
    assert [s["line"] for s in out] == [3, 7], out
    assert out[0]["shadowed_by"] == 2 and out[1]["shadowed_by"] == 6
    # Same action shadow is not reported (harmless redundancy)
    same = rows + [dict(action="allow", proto="tcp", src="10.3.1.0/24", dst="*", port="22")]
    assert len(analyse(same)) == 2
    # IPv6 works
    v6 = [
        dict(action="allow", proto="tcp", src="2001:db8::/32", dst="*", port="*"),
        dict(action="deny", proto="tcp", src="2001:db8::1", dst="*", port="22"),
    ]
    assert len(analyse(v6)) == 1
    # Mixed families never cover each other
    mixed = [dict(action="allow", proto="*", src="0.0.0.0/0", dst="*", port="*"), dict(action="deny", proto="*", src="2001:db8::/32", dst="*", port="*")]
    assert analyse(mixed) == []
    try:
        parse_net("10.0.0.0/33")
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError for bad mask")
    print("self-test ok")


def _file_error(e: OSError, out=None) -> int:
    """One line `error: <file>: <reason>`; return exit code 2."""
    import sys
    print(f"error: {getattr(e, 'filename', None) or e}: {e.strerror or e}",
          file=out if out is not None else sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        import sys

        if "--self-test" in sys.argv:
            _self_test()
        else:
            raise SystemExit(main())
    except OSError as e:
        raise SystemExit(_file_error(e))
