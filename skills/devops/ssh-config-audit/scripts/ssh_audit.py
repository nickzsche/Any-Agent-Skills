#!/usr/bin/env python3
"""Audit an OpenSSH client config for duplicates, shadowing and broken references.

Usage:
  python3 ssh_audit.py ~/.ssh/config [--allow-wildcard-first] [--json]
  python3 ssh_audit.py --self-test

Exit 0 when no ERROR findings, 1 when errors exist, 2 on unreadable input.
Stdlib only. Read-only.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path


def parse_config(text: str) -> list[dict]:
    """Return blocks: [{'line': n, 'hosts': [...], 'options': {key: [values]}}]."""
    blocks: list[dict] = []
    global_opts: dict[str, list[str]] = {}
    current: dict | None = None
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        parts = line.split(None, 1)
        key = parts[0].lower()
        val = parts[1].strip() if len(parts) > 1 else ""
        if key == "host":
            current = {"line": lineno, "hosts": val.split(), "options": {}}
            blocks.append(current)
        elif current is None:
            global_opts.setdefault(key, []).append(val)
        else:
            current["options"].setdefault(key, []).append(val)
    out: list[dict] = []
    if global_opts:
        out.append({"line": 0, "hosts": ["* (global)"], "options": global_opts, "global": True})
    out.extend(blocks)
    return out


def audit(text: str, allow_wildcard_first: bool = False) -> list[tuple[str, int, str]]:
    blocks = parse_config(text)
    problems: list[tuple[str, int, str]] = []
    seen: dict[str, int] = {}
    star_blocks: list[int] = []
    for block in blocks:
        if block.get("global"):
            continue
        hosts = block["hosts"]
        for host in hosts:
            if host in seen:
                problems.append(("ERROR", block["line"], f"duplicate Host '{host}' (first at line {seen[host]})"))
            elif host != "*" and star_blocks and not allow_wildcard_first:
                problems.append((
                    "WARN", block["line"],
                    f"Host '{host}' comes after Host '*' (line {star_blocks[0]}); options from '*' win and cannot be overridden",
                ))
            seen.setdefault(host, block["line"])
        if "*" in hosts:
            star_blocks.append(block["line"])
        for port in block["options"].get("port", []):
            if not port.isdigit() or not (1 <= int(port) <= 65535):
                problems.append(("ERROR", block["line"], f"invalid Port '{port}' for {hosts[0]}"))
        for jump in block["options"].get("proxyjump", []):
            first = jump.split(",")[0].split("@")[-1]
            if first and first not in seen and ":" not in first:
                problems.append(("WARN", block["line"], f"ProxyJump '{first}' is not a Host alias defined earlier"))
        for ident in block["options"].get("identityfile", []):
            p = Path(os.path.expanduser(ident))
            if ident.startswith(("~", "/")) and not p.exists():
                problems.append(("WARN", block["line"], f"IdentityFile '{ident}' not found on disk"))
    return problems


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    sample = """
Host web-prod
  HostName 203.0.113.10
  User deploy
  Port 22
  IdentityFile ~/.ssh/web_prod

Host web-prod
  HostName 203.0.113.11

Host *
  ServerAliveInterval 60

Host db
  HostName 10.0.0.5
  Port 70000
  ProxyJump bastion

Host app-*
  HostName 10.0.0.9
"""
    # Credentials must be host-kw ordered: Host * is before db here, so db warns.
    problems = audit(sample)
    msgs = [m for _, _, m in problems]
    assert any("duplicate Host 'web-prod'" in m for m in msgs), problems
    assert any("invalid Port '70000'" in m for m in msgs), problems
    assert any("ProxyJump 'bastion'" in m for m in msgs), problems
    assert any("IdentityFile" in m for m in msgs), problems
    assert any("Host 'db' comes after Host '*'" in m for m in msgs), problems
    # wildcard first is a warning; flag suppresses the ordering warning
    wf = "Host *\n  User x\n\nHost web\n  HostName 1.2.3.4\n"
    assert any("comes after Host '*'" in m for _, _, m in audit(wf))
    assert not any("comes after Host '*'" in m for _, _, m in audit(wf, allow_wildcard_first=True))
    clean = "Host web\n  HostName 1.2.3.4\n  User deploy\n"
    assert audit(clean) == []
    print("self-test ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("config", nargs="?")
    ap.add_argument("--allow-wildcard-first", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if not args.config:
        ap.print_help()
        return 2
    try:
        text = Path(os.path.expanduser(args.config)).read_text(encoding="utf-8")
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    problems = audit(text, args.allow_wildcard_first)
    if args.json:
        print(json.dumps([{"severity": k, "line": l, "message": m} for k, l, m in problems], indent=2))
    else:
        for kind, line, msg in problems:
            print(f"{kind:<5} line {line}: {msg}")
        print(f"{len(problems)} findings" if problems else "config clean")
    return 1 if any(k == "ERROR" for k, _, _ in problems) else 0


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
