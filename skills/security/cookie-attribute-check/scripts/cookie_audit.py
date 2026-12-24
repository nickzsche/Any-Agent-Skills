#!/usr/bin/env python3
"""Audit Set-Cookie header strings for missing or conflicting security attributes.

Usage:
  python3 cookie_audit.py --header 'sid=abc; Path=/; HttpOnly'
  python3 cookie_audit.py --file cookies.txt        # one Set-Cookie value per line
  python3 cookie_audit.py --self-test
"""
from __future__ import annotations

import argparse
import json
import sys


def parse(header: str) -> dict:
    parts = [p.strip() for p in header.strip().split(";") if p.strip()]
    if not parts:
        raise ValueError("empty Set-Cookie header")
    name, _, value = parts[0].partition("=")
    attrs: dict[str, str] = {}
    for p in parts[1:]:
        k, _, v = p.partition("=")
        attrs[k.strip().lower()] = v.strip()
    return {"name": name.strip(), "value": value.strip(), "attrs": attrs}


def audit(header: str) -> dict:
    c = parse(header)
    a = c["attrs"]
    name = c["name"]
    secure = "secure" in a
    httponly = "httponly" in a
    same = a.get("samesite", "").lower()
    domain = a.get("domain", "")
    findings: list[tuple[str, str]] = []

    if not secure:
        findings.append(("high", "missing Secure"))
    if not httponly:
        findings.append(("medium", "missing HttpOnly"))
    if not same:
        findings.append(("medium", "missing SameSite"))
    elif same == "none" and not secure:
        findings.append(("high", "SameSite=None without Secure is rejected by browsers"))
    if domain.startswith("."):
        findings.append(("medium", "Domain with leading dot widens the cookie to all subdomains"))
    if name.lower().startswith("__host-"):
        if not secure or "domain" in a or a.get("path") != "/":
            findings.append(("high", "__Host- prefix requires Secure, no Domain and Path=/"))
    if name.lower().startswith("__secure-") and not secure:
        findings.append(("high", "__Secure- prefix requires Secure"))
    if "max-age" not in a and "expires" not in a:
        findings.append(("info", "no Max-Age/Expires: session cookie"))

    return {"cookie": name, "attrs": sorted(a), "findings": findings}


def severity_rank(s: str) -> int:
    return {"high": 0, "medium": 1, "info": 2}[s]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--header")
    ap.add_argument("--file")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if a.self_test:
        bad = audit("sid=abc; Path=/")
        assert [f[1] for f in bad["findings"]][:2] == ["missing Secure", "missing HttpOnly"], bad
        good = audit("sid=abc; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=3600")
        assert good["findings"] == [], good
        broken = audit("sid=abc; SameSite=None; Secure; HttpOnly")
        assert broken["findings"] == [("info", "no Max-Age/Expires: session cookie")], broken
        host = audit("__Host-sid=abc; Path=/; Secure")
        assert host["findings"] == [("medium", "missing HttpOnly"), ("medium", "missing SameSite"), ("info", "no Max-Age/Expires: session cookie")], host
        try:
            parse("")
            raise AssertionError("expected ValueError")
        except ValueError:
            pass
        print("self-test ok")
        return 0

    if a.header:
        results = [audit(a.header)]
    elif a.file:
        with open(a.file, encoding="utf-8") as fh:
            results = [audit(line) for line in fh if line.strip() and not line.startswith("#")]
    else:
        ap.error("pass --header or --file")

    if a.json:
        print(json.dumps(results, indent=2))
    else:
        for r in results:
            print(f"{r['cookie']}  [{', '.join(r['attrs']) or 'no attributes'}]")
            if not r["findings"]:
                print("  ok")
            for sev, msg in sorted(r["findings"], key=lambda f: severity_rank(f[0])):
                print(f"  {sev.upper():<6} {msg}")
    return 1 if any(f[0] == "high" for r in results for f in r["findings"]) else 0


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
