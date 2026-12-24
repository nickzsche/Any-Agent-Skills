#!/usr/bin/env python3
"""Audit SPF and DMARC TXT records for a domain from raw DNS TXT lines.

Input is a text file with one TXT record per line (as printed by
`dig TXT example.com +short`), or --spf/--dmarc strings directly.

Usage:
  python3 email_auth_check.py --file records.txt [--json]
  python3 email_auth_check.py --spf "v=spf1 ..." --dmarc "v=DMARC1; ..."
  python3 email_auth_check.py --self-test
"""
from __future__ import annotations

import argparse
import json
import re
import sys

SPF_LOOKUP_MECHS = {"include", "a", "mx", "ptr", "exists", "redirect"}


def unquote(line: str) -> str:
    line = line.strip()
    if line.startswith('"') and line.endswith('"'):
        parts = re.findall(r'"([^"]*)"', line)
        return "".join(parts) if parts else line.strip('"')
    return line


def audit_spf(record: str | None) -> dict:
    if not record:
        return {"present": False, "problems": ["no SPF record"], "lookups": 0}
    problems = []
    terms = record.split()
    if not terms or terms[0].lower() != "v=spf1":
        problems.append("does not start with v=spf1")
    lookups = 0
    for t in terms[1:]:
        base = t.lstrip("+-~?").split("=")[0].split(":")[0].lower()
        if base in SPF_LOOKUP_MECHS:
            lookups += 1
        if t in ("+all", "all"):
            problems.append("ends with +all / all (allows anyone to send)")
    if lookups > 10:
        problems.append(f"{lookups} DNS lookups (>10 breaks SPF per RFC 7208)")
    if "redirect=" in record.lower() and any(t.lower().startswith("all") or t.lower().endswith("all") for t in terms):
        problems.append("redirect= combined with an all mechanism")
    if not any(re.sub(r"^[+\-~?]", "", t).lower().endswith("all") for t in terms):
        problems.append("no all mechanism (implicit neutral, weak)")
    return {"present": True, "lookups": lookups, "problems": problems, "record": record}


def audit_dmarc(record: str | None) -> dict:
    if not record:
        return {"present": False, "policy": None, "problems": ["no DMARC record"]}
    problems = []
    tags = {}
    for part in record.split(";"):
        if "=" in part:
            k, v = part.split("=", 1)
            tags[k.strip().lower()] = v.strip()
    policy = tags.get("p")
    if policy not in ("none", "quarantine", "reject"):
        problems.append("missing or invalid p= tag")
    if policy == "none":
        problems.append("p=none monitors only, does not block spoofing")
    if "rua" not in tags:
        problems.append("no rua= aggregate reporting address")
    if "pct" in tags and tags["pct"] != "100":
        problems.append(f"pct={tags['pct']} leaves part of mail unenforced")
    if "sp" not in tags and policy:
        problems.append(f"no sp= so subdomains inherit p={policy}")
    return {"present": True, "policy": policy, "tags": tags, "problems": problems, "record": record}


def classify(lines: list[str]) -> tuple[str | None, str | None]:
    spf = dmarc = None
    for line in lines:
        rec = unquote(line)
        if rec.lower().startswith("v=spf1"):
            spf = spf or rec
        elif rec.upper().startswith("V=DMARC1"):
            dmarc = dmarc or rec
    return spf, dmarc


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--file")
    ap.add_argument("--spf")
    ap.add_argument("--dmarc")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if a.self_test:
        r = audit_spf("v=spf1 include:_spf.google.com include:mailgun.org ~all")
        assert r["lookups"] == 2 and r["problems"] == [], r
        bad = audit_spf("v=spf1 +all")
        assert any("+all" in p for p in bad["problems"]), bad
        many = "v=spf1 " + " ".join(f"include:a{i}.example.com" for i in range(11)) + " ~all"
        assert any(">10" in p for p in audit_spf(many)["problems"])
        d = audit_dmarc("v=DMARC1; p=reject; rua=mailto:d@example.com; sp=reject")
        assert d["policy"] == "reject" and d["problems"] == [], d
        d2 = audit_dmarc("v=DMARC1; p=none")
        assert any("p=none" in p for p in d2["problems"]) and any("rua" in p for p in d2["problems"])
        s, m = classify(['"v=spf1 mx ~all"', '"v=DMARC1; p=quarantine; rua=mailto:d@ex.com"'])
        assert s.startswith("v=spf1") and m.startswith("v=DMARC1")
        print("self-test ok")
        return 0

    lines: list[str] = []
    if a.file:
        lines = open(a.file, encoding="utf-8").read().splitlines()
    if a.spf:
        lines.append(a.spf)
    if a.dmarc:
        lines.append(a.dmarc)
    if not lines:
        ap.error("provide --file or --spf/--dmarc")
    spf_rec, dmarc_rec = classify(lines)
    spf = audit_spf(spf_rec)
    dmarc = audit_dmarc(dmarc_rec)
    out = {
        "spf": spf,
        "dmarc": dmarc,
        "problems": [f"SPF: {p}" for p in spf["problems"]] + [f"DMARC: {p}" for p in dmarc["problems"]],
    }
    if a.json:
        print(json.dumps(out, indent=2))
    else:
        print("Email authentication audit")
        print(f"SPF    {'found' if spf['present'] else 'MISSING'} ({spf.get('lookups', 0)} DNS lookups)")
        if spf.get("record"):
            print(f"  record: {spf['record']}")
        print(f"DMARC  {'found' if dmarc['present'] else 'MISSING'} (policy {dmarc.get('policy')})")
        if dmarc.get("record"):
            print(f"  record: {dmarc['record']}")
        print(f"problems: {len(out['problems'])}")
        for p in out["problems"]:
            print(f"  - {p}")
    return 1 if out["problems"] else 0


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
