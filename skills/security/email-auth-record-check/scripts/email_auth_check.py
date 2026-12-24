#!/usr/bin/env python3
"""Audit a domain's SPF, DMARC and MX records from saved dig output (no network).

Input is a text file holding either format, mixed freely:
  dig +noall +answer TXT example.com   -> 'example.com. 300 IN TXT "v=spf1 ..."'
  dig +short TXT example.com           -> '"v=spf1 ..."'
Only the first format carries names, so only it lets nested includes be counted.

Usage:
  python3 email_auth_check.py --file dig.txt [--domain example.com] [--json]
  python3 email_auth_check.py --spf "v=spf1 ..." --dmarc "v=DMARC1; ..."
  python3 email_auth_check.py --self-test

Exit 0 when clean, 1 when there are problems, 2 on bad input.
"""
from __future__ import annotations

import argparse
import json
import re
import sys

# RFC 7208 section 4.6.4: these cost a DNS lookup, and 10 is the limit for the whole tree
LOOKUP = {"include", "a", "mx", "ptr", "exists"}
ANSWER = re.compile(r"^(\S+)\s+\d+\s+IN\s+(TXT|MX|CNAME)\s+(.+)$", re.I)
SHORT_MX = re.compile(r"^\d+\s+\S+$")


def norm(name: str) -> str:
    return name.strip().rstrip(".").lower()


def unquote(text: str) -> str:
    """dig prints long TXT records as several quoted strings; DNS joins them with no space."""
    parts = re.findall(r'"((?:[^"\\]|\\.)*)"', text)
    return "".join(parts) if parts else text.strip()


class Zone:
    def __init__(self, lines: list[str]):
        self.txt: dict[str, list[str]] = {}
        self.mx: dict[str, list[str]] = {}
        self.cname: dict[str, str] = {}
        self.order: list[str] = []
        for line in lines:
            line = line.strip()
            if not line or line.startswith((";", "#")):
                continue
            m = ANSWER.match(line)
            if m:
                name, kind, value = norm(m[1]), m[2].upper(), m[3]
                self.order.append(name)
            else:
                name, value = "", line
                kind = "MX" if SHORT_MX.match(line) else "TXT"
            if kind == "CNAME":
                self.cname[name] = norm(value)
            elif kind == "MX":
                self.mx.setdefault(name, []).append(value.strip())
            else:
                self.txt.setdefault(name, []).append(unquote(value))

    def lookup(self, name: str) -> list[str] | None:
        """TXT records at a name, following CNAMEs. None = the name is not in the input."""
        for _ in range(8):
            if name not in self.cname:
                break
            name = self.cname[name]
        return self.txt.get(name)

    def guess_domain(self) -> str:
        for name in self.order:
            if name.startswith("_dmarc."):
                return name[len("_dmarc."):]
        return self.order[0] if self.order else ""


def pick(records: list[str] | None, version: str) -> list[str]:
    return [r for r in records or [] if re.match(re.escape(version) + r"(?=[\s;]|$)", r, re.I)]


def spf_terms(record: str) -> list[tuple[str, str, str]]:
    """(qualifier, name, value): '~all' -> ('~','all',''), 'a/24' -> ('+','a','')."""
    out = []
    for t in record.split()[1:]:
        m = re.match(r"([+\-~?]?)([a-z][a-z0-9_.-]*)(?:[:=]([^/]*))?", t, re.I)
        if m:
            out.append((m[1] or "+", m[2].lower(), norm(m[3] or "")))
    return out


def count_lookups(record: str, zone: Zone, path: tuple[str, ...], missing: list[str],
                  problems: list[str]) -> int:
    terms = spf_terms(record)
    has_all = any(n == "all" for _, n, _ in terms)
    total = 0
    for _, name, value in terms:
        follow = name == "include" or (name == "redirect" and not has_all)
        if name in LOOKUP or follow:
            total += 1
        if not follow:
            continue
        if value in path:
            problems.append(f"{name} loop at {value} (permerror)")
            continue
        found = None if "%{" in value else zone.lookup(value)
        if found is None:
            if value not in missing:
                missing.append(value)
            continue
        child = pick(found, "v=spf1")
        if len(child) != 1:
            problems.append(f"{name} {value} has {len(child)} SPF records, needs exactly 1 (permerror)")
            continue
        total += count_lookups(child[0], zone, path + (value,), missing, problems)
    return total


def audit_spf(records: list[str], zone: Zone, domain: str = "") -> dict:
    if not records:
        return {"record": None, "lookups": 0, "not_expanded": [], "problems": ["no SPF record"]}
    record, problems, missing = records[0], [], []
    if len(records) > 1:
        problems.append(f"{len(records)} SPF records: receivers return permerror, merge them into one")
    terms = spf_terms(record)
    lookups = count_lookups(record, zone, (domain,), missing, problems)
    if lookups > 10:
        problems.append(f"{lookups} DNS lookups, limit is 10 (permerror)")
    alls = [q for q, n, _ in terms if n == "all"]
    redirect = any(n == "redirect" for _, n, _ in terms)
    if "+" in alls:
        problems.append("+all lets any server send as this domain")
    elif "?" in alls:
        problems.append("?all is neutral, same as having no policy")
    elif not alls and not redirect:
        problems.append("no all mechanism: unlisted servers get neutral")
    if alls and redirect:
        problems.append("redirect= is ignored because the record has an all mechanism")
    if any(n == "ptr" for _, n, _ in terms):
        problems.append("ptr is deprecated by RFC 7208, replace it with ip4/ip6")
    return {"record": record, "lookups": lookups, "not_expanded": missing, "problems": problems}


def audit_dmarc(records: list[str]) -> dict:
    if not records:
        return {"record": None, "policy": None, "problems": ["no DMARC record"]}
    problems = []
    if len(records) > 1:
        problems.append(f"{len(records)} DMARC records: receivers ignore all of them")
    tags = {}
    for part in records[0].split(";"):
        k, eq, v = part.partition("=")
        if eq:
            tags[k.strip().lower()] = v.strip()
    policy = tags.get("p", "").lower()
    if policy not in ("none", "quarantine", "reject"):
        problems.append("missing or invalid p= tag")
    elif policy == "none":
        problems.append("p=none only monitors, spoofed mail is still delivered")
    elif tags.get("sp", policy).lower() == "none":
        problems.append(f"sp=none leaves subdomains unprotected although p={policy}")
    if tags.get("pct", "100") != "100":
        problems.append(f"pct={tags['pct']} applies the policy to only part of the mail")
    if "rua" not in tags:
        problems.append("no rua= address, so no aggregate reports")
    return {"record": records[0], "policy": policy or None, "problems": problems}


def audit_mx(hosts: list[str]) -> dict:
    null = any(re.fullmatch(r"\d+\s+\.", h) for h in hosts)
    problems = ["null MX (0 .) next to other MX records, RFC 7505 allows it only alone"] \
        if null and len(hosts) > 1 else []
    return {"hosts": hosts, "null": null, "problems": problems}


def audit(lines: list[str], domain: str = "") -> dict:
    zone = Zone(lines)
    domain = norm(domain) or zone.guess_domain()
    named = [r for r in zone.lookup(domain) or []] if domain else []
    bare = zone.txt.get("", [])
    spf = audit_spf(pick(named + bare, "v=spf1"), zone, domain)
    dmarc = audit_dmarc(pick((zone.lookup(f"_dmarc.{domain}") or []) + bare, "v=DMARC1"))
    mx = audit_mx(zone.mx.get(domain, []) + (zone.mx.get("", []) if domain else []))
    problems = [f"{k}: {p}" for k, d in (("SPF", spf), ("DMARC", dmarc), ("MX", mx)) for p in d["problems"]]
    return {"domain": domain or None, "spf": spf, "dmarc": dmarc, "mx": mx, "problems": problems}


def render(r: dict) -> str:
    spf, dmarc, mx = r["spf"], r["dmarc"], r["mx"]
    more = "at least " if spf["not_expanded"] else ""
    out = [f"Email authentication audit ({r['domain'] or 'unnamed records'})",
           f"SPF    {spf['record'] or 'MISSING'}"]
    if spf["record"]:
        out.append(f"       {more}{spf['lookups']} of 10 DNS lookups")
    if spf["not_expanded"]:
        out.append(f"       not in input: {', '.join(spf['not_expanded'])}")
    out.append(f"DMARC  {dmarc['record'] or 'MISSING'}")
    out.append("MX     " + ("null MX, domain receives no mail" if mx["null"]
                            else ", ".join(mx["hosts"]) or "not in input"))
    out.append(f"problems: {len(r['problems'])}")
    return "\n".join(out + [f"  - {p}" for p in r["problems"]])


def self_test() -> int:
    import io
    assert _file_error(FileNotFoundError(2, "No such file or directory", "x"), out=io.StringIO()) == 2

    def spf(record: str, *extra: str) -> dict:
        return audit([f'd.example. 1 IN TXT "{record}"', *extra], "d.example")["spf"]

    # RFC 7208 4.6.4: include, a, mx, ptr, exists, redirect count; all, ip4, ip6 do not
    r = spf("v=spf1 a/24 mx:m.example exists:e.example ip4:192.0.2.1 ip6:2001:db8::1 -all")
    assert r["lookups"] == 3 and r["problems"] == [], r
    # 1 (include) + 2 (its a and mx) = 3; the child's own ~all does not matter
    r = spf("v=spf1 include:c.example -all", 'c.example. 1 IN TXT "v=spf1 a mx ~all"')
    assert r["lookups"] == 3 and r["not_expanded"] == [], r
    assert spf("v=spf1 include:c.example -all")["not_expanded"] == ["c.example"]
    # exactly 10 is allowed, 11 is not
    ten = " ".join(f"a:h{i}.example" for i in range(10))
    assert spf(f"v=spf1 {ten} -all")["problems"] == []
    assert "11 DNS lookups" in spf(f"v=spf1 {ten} mx -all")["problems"][0]
    # a host ending in "all" is not an all mechanism
    assert spf("v=spf1 include:firewall")["problems"] == ["no all mechanism: unlisted servers get neutral"]
    for t in ("all", "+all", "+ALL"):
        assert "+all" in spf(f"v=spf1 {t}")["problems"][0], t
    assert spf("v=spf1 redirect=r.example")["problems"] == []
    assert "loop" in spf("v=spf1 include:d.example -all")["problems"][0]
    assert "0 SPF records" in spf("v=spf1 include:c.example -all", 'c.example. 1 IN TXT "hello"')["problems"][0]
    assert "2 SPF records" in audit(['"v=spf1 -all"', '"v=spf1 mx -all"'])["spf"]["problems"][0]
    # v=spf10 is not SPF
    assert audit(['"v=spf10 -all"'])["spf"]["problems"] == ["no SPF record"]

    def dmarc(record: str) -> list[str]:
        return audit([f'"{record}"'])["dmarc"]["problems"]

    # subdomains inherit p= when sp= is absent (RFC 7489 6.3), so that is not a problem
    assert dmarc("v=DMARC1; p=reject; rua=mailto:d@example.com") == []
    assert dmarc("v=DMARC1; p=reject; sp=none; rua=mailto:d@example.com") == \
        ["sp=none leaves subdomains unprotected although p=reject"]
    assert len(dmarc("v=DMARC1; p=none")) == 2  # p=none, no rua
    assert dmarc("v=DMARC1; p=block; rua=mailto:d@example.com") == ["missing or invalid p= tag"]

    # a TXT record split into two strings is joined without a space
    assert unquote('"v=spf1 inc" "lude:a.example -all"') == "v=spf1 include:a.example -all"
    r = audit(["_dmarc.d.example. 1 IN CNAME v.example.", 'v.example. 1 IN TXT "v=DMARC1; p=reject"',
               "d.example. 1 IN MX 0 ."])
    assert r["domain"] == "d.example" and r["dmarc"]["policy"] == "reject" and r["mx"]["null"], r
    print("self-test ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--file", help="saved dig output, or - for stdin")
    ap.add_argument("--domain", help="default: taken from the _dmarc name, else the first name")
    ap.add_argument("--spf")
    ap.add_argument("--dmarc")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    lines: list[str] = []
    if a.file == "-":
        lines = sys.stdin.read().splitlines()
    elif a.file:
        with open(a.file, encoding="utf-8") as f:
            lines = f.read().splitlines()
    lines += [x for x in (a.spf, a.dmarc) if x]
    if not lines:
        ap.error("provide --file or --spf/--dmarc")
    r = audit(lines, a.domain or "")
    print(json.dumps(r, indent=2) if a.json else render(r))
    return 1 if r["problems"] else 0


def _file_error(e: OSError, out=None) -> int:
    """One line `error: <file>: <reason>`; return exit code 2."""
    print(f"error: {getattr(e, 'filename', None) or e}: {e.strerror or e}",
          file=out if out is not None else sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except OSError as e:
        raise SystemExit(_file_error(e))
