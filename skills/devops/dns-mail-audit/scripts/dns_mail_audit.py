#!/usr/bin/env python3
"""Resolve DNS records for a domain and check mail-related ones for consistency.

Usage:
  python3 dns_mail_audit.py example.com [--json]
  python3 dns_mail_audit.py --self-test   (offline, uses fixture answers)

Uses Python's socket (no dig needed): A, AAAA, MX via getaddrinfo-style lookups
where available; TXT/MX need dnspython (import dns) and are skipped without it.
"""
from __future__ import annotations

import argparse
import json
import socket
import sys

try:
    import dns.resolver  # type: ignore
    HAVE_DNSPYTHON = True
except ImportError:
    HAVE_DNSPYTHON = False


def audit(domain: str, resolver=None, lookup=None) -> dict:
    """`lookup(domain, family)` -> list of IPs; defaults to socket.getaddrinfo (network)."""
    res: dict = {"domain": domain, "a": [], "aaaa": [], "mx": [], "txt": [], "spf": None,
                 "dmarc": None, "warnings": []}
    lookup = lookup or (lambda d, fam: [ai[4][0] for ai in socket.getaddrinfo(d, None, fam)])
    for fam, key in ((socket.AF_INET, "a"), (socket.AF_INET6, "aaaa")):
        try:
            res[key] = sorted(set(lookup(domain, fam)))
        except (socket.gaierror, OSError):
            pass
    if resolver:
        for rt, key in (("MX", "mx"), ("TXT", "txt")):
            try:
                ans = resolver.resolve(domain, rt)
                res[key] = sorted(str(r).replace('"', "").strip() for r in ans)
            except Exception:
                pass
        try:
            d = resolver.resolve(f"_dmarc.{domain}", "TXT")
            res["dmarc"] = str(d[0]).replace('"', "")
        except Exception:
            pass
    if res["mx"] and not res["a"] and not res["aaaa"]:
        res["warnings"].append("MX present but no A/AAAA record")
    for t in res["txt"]:
        if t.lower().startswith("v=spf1"):
            res["spf"] = t
    if res["mx"] and res["spf"] is None:
        res["warnings"].append("mail sent from this domain: no SPF record on it")
    if res["dmarc"] is None:
        res["warnings"].append("no DMARC record at _dmarc." + domain)
    return res


class FakeResolver:
    def __init__(self, answers):
        self.answers = answers

    def resolve(self, name, rt):
        key = (name, rt)
        if key not in self.answers:
            raise KeyError(key)
        return self.answers[key]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("domain", nargs="?")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if args.self_test:
        offline = lambda d, fam: (_ for _ in ()).throw(socket.gaierror(8, "offline"))
        dom = "mail.example.invalid"
        fx = {(dom, "MX"): ["10 mail.example.com."],
              (dom, "TXT"): ['"v=spf1 mx -all"'],
              (f"_dmarc.{dom}", "TXT"): ['"v=DMARC1; p=reject"']}
        res = audit(dom, FakeResolver(fx), offline)
        assert res["spf"] == "v=spf1 mx -all" and res["dmarc"] == "v=DMARC1; p=reject", res
        assert res["warnings"] == ["MX present but no A/AAAA record"], res
        res = audit(dom, FakeResolver({}), offline)
        assert res["spf"] is None and any("DMARC" in w for w in res["warnings"]), res
        print("self-test ok")
        return 0

    if not args.domain:
        ap.error("domain required")
    resolver = dns.resolver if HAVE_DNSPYTHON else None  # type: ignore[attr-defined]
    res = audit(args.domain, resolver)
    if not HAVE_DNSPYTHON:
        res["warnings"].append("dnspython not installed: TXT/MX/DMARC lookups skipped (pip install dnspython)")
    if args.json:
        print(json.dumps(res, indent=2))
        return 0
    print(f"{res['domain']}")
    for key, label in (("a", "A"), ("aaaa", "AAAA"), ("mx", "MX"), ("txt", "TXT")):
        print(f"  {label:<5} {', '.join(res[key]) or '-'}")
    print(f"  SPF   {res['spf'] or '-'}")
    print(f"  DMARC {res['dmarc'] or '-'}")
    for w in res["warnings"]:
        print(f"  ! {w}")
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
