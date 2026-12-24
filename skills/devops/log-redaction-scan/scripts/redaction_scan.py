#!/usr/bin/env python3
"""Scan a log or text file for personal data and credentials before sharing.

Usage:
  python3 redaction_scan.py app.log
  python3 redaction_scan.py app.log --json
  python3 redaction_scan.py --self-test
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

PATTERNS = [
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b")),
    ("api_key", re.compile(r"\b(?:sk|pk|rk)-[A-Za-z0-9_-]{16,}\b")),
    ("github_token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b")),
    ("aws_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("slack_token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("bearer", re.compile(r"\bBearer\s+[A-Za-z0-9._-]{16,}")),
    ("email", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("card", re.compile(r"\b(?:\d[ -]?){12,19}\b")),
    ("ipv4", re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")),
]


def luhn_ok(digits: str) -> bool:
    total = 0
    for i, ch in enumerate(reversed(digits)):
        d = ord(ch) - 48
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def valid_ip(s: str) -> bool:
    return all(0 <= int(part) <= 255 for part in s.split("."))


def mask(value: str, kind: str) -> str:
    if kind == "email" and "@" in value:
        local, domain = value.split("@", 1)
        return (local[:1] or "*") + "***@" + domain
    if kind == "card":
        digits = re.sub(r"\D", "", value)
        if len(digits) <= 8:
            return "*" * len(digits)
        return digits[:4] + "*" * (len(digits) - 8) + digits[-4:]
    if len(value) <= 4:
        return "*" * len(value)
    return value[:2] + "***" + value[-2:]


def scan_text(text: str) -> list[dict]:
    findings = []
    for lineno, line in enumerate(text.splitlines(), 1):
        taken: list[tuple[int, int]] = []
        for kind, pattern in PATTERNS:
            for m in pattern.finditer(line):
                raw = m.group(0)
                if kind == "card":
                    digits = re.sub(r"\D", "", raw)
                    if not 13 <= len(digits) <= 19 or not luhn_ok(digits):
                        continue
                if kind == "ipv4" and not valid_ip(raw):
                    continue
                start, end = m.span()
                if any(s < end and start < e for s, e in taken):
                    continue
                taken.append((start, end))
                findings.append({"line": lineno, "kind": kind,
                                 "match": raw, "masked": mask(raw, kind)})
    return findings


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("path", nargs="?", type=Path)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if args.self_test:
        jwt = ("eyJhbGciOiJIUzI1NiJ9."
               + "eyJzdWIiOiIxMjM0NTY3ODkwIn0."
               + "abcdefghijklmnopqrstuvwxyz")
        ghtok = "ghp_" + "A" * 24
        awskey = "AKIA" + "ABCDEFGHIJKLMNOP"
        sample = "\n".join([
            "user alice@example.com logged in from 192.168.1.10",
            "card 4111 1111 1111 1111 charged",
            f"token {jwt}",
            f"key {ghtok} and gw {awskey}",
            "order 1234 5678 9012 3456 is not a card",
        ])
        got = scan_text(sample)
        kinds = [f["kind"] for f in got]
        assert kinds.count("email") == 1, got
        assert kinds.count("card") == 1, got
        assert kinds.count("jwt") == 1, got
        assert kinds.count("github_token") == 1, got
        assert kinds.count("aws_key") == 1, got
        assert kinds.count("ipv4") == 1, got
        assert got[0]["masked"] == "a***@example.com", got[0]
        cards = [f for f in got if f["kind"] == "card"]
        assert cards[0]["line"] == 2 and cards[0]["masked"] == "4111********1111", cards
        assert scan_text("nothing sensitive here") == []
        print("self-test ok")
        return 0

    if args.path is None or not args.path.is_file():
        print("error: pass a log file", file=sys.stderr)
        return 2
    findings = scan_text(args.path.read_text(encoding="utf-8", errors="replace"))
    if args.json:
        print(json.dumps({"findings": findings, "count": len(findings)}, indent=2))
    else:
        for f in findings:
            print(f"line {f['line']:<5} {f['kind']:<12} {f['masked']}")
        print(f"{len(findings)} finding(s) in {args.path}")
    return 1 if findings else 0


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
