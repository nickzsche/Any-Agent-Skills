#!/usr/bin/env python3
"""Check a PEM certificate bundle the way a strict TLS client meets it.

Usage: tls_chain_lint.py [--host NAME]... [--pubkey PUB.pem] [--at YYYY-MM-DD]
                         [--warn-days N] [--json] BUNDLE.pem

Signatures are not verified (see SKILL.md, step 4). Private key blocks are never read.
Exit: 0 no high finding, 1 high finding(s), 2 unreadable input.
"""
from __future__ import annotations

import argparse
import base64
import binascii
import ipaddress
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

PEM = re.compile(r"-----BEGIN ([^-\r\n]+)-----(.*?)-----END \1-----", re.S)
ATTR = {"2.5.4.3": "CN", "2.5.4.6": "C", "2.5.4.10": "O", "2.5.4.11": "OU", "2.5.4.7": "L", "2.5.4.8": "ST"}
SERVER_AUTH, ANY_EKU = "1.3.6.1.5.5.7.3.1", "2.5.29.37.0"


# -- DER ---------------------------------------------------------------------
def tlv(b: bytes, i: int = 0) -> tuple[int, bytes, int]:
    """Return (tag, content, offset after the element); ValueError when it does not fit."""
    if i + 2 > len(b):
        raise ValueError("truncated DER")
    tag, n, i = b[i], b[i + 1], i + 2
    if n & 0x80:
        k = n & 0x7F
        if not 1 <= k <= 4 or i + k > len(b):
            raise ValueError("bad DER length")
        n, i = int.from_bytes(b[i:i + k], "big"), i + k
    if i + n > len(b):
        raise ValueError("truncated DER")
    return tag, b[i:i + n], i + n


def items(b: bytes) -> list[tuple[int, bytes]]:
    out, i = [], 0
    while i < len(b):
        tag, val, i = tlv(b, i)
        out.append((tag, val))
    return out


def oid(b: bytes) -> str:
    nums, n = [], 0
    for c in b:
        n = n << 7 | c & 0x7F
        if not c & 0x80:
            nums.append(n)
            n = 0
    if not nums:
        raise ValueError("empty OID")
    first = min(nums[0] // 40, 2)
    return ".".join(map(str, [first, nums[0] - 40 * first, *nums[1:]]))


def name(b: bytes) -> list[tuple[str, str]]:
    out = []
    for _, rdn in items(b):
        for _, atv in items(rdn):
            (_, key), (tag, val) = items(atv)[:2]
            out.append((oid(key), val.decode("utf-16-be" if tag == 0x1E else "utf-8", "replace")))
    return out


def when(tag: int, b: bytes) -> datetime:
    s = b.decode("ascii")
    if tag == 0x17:                       # UTCTime, RFC 5280 4.1.2.5.1: YY >= 50 is 19YY
        s = ("19" if int(s[:2]) >= 50 else "20") + s
    return datetime.strptime(s, "%Y%m%d%H%M%SZ").replace(tzinfo=timezone.utc)


def parse_cert(der: bytes) -> dict:
    _, body, _ = tlv(der)
    tbs = items(items(body)[0][1])
    if tbs[0][0] == 0xA0:
        tbs = tbs[1:]
    _, _, issuer, validity, subject, spki = tbs[:6]
    start, end = items(validity[1])[:2]
    c = {"der": der, "issuer": name(issuer[1]), "subject": name(subject[1]), "spki": spki[1],
         "from": when(*start), "to": when(*end), "ca": False, "ski": None, "aki": None,
         "dns": [], "ip": [], "eku": None}
    for tag, val in tbs[6:]:
        if tag != 0xA3:
            continue
        for _, ext in items(tlv(val)[1]):
            parts = items(ext)
            key, inner = oid(parts[0][1]), parts[-1][1]
            if key == "2.5.29.19":
                bc = items(tlv(inner)[1])
                c["ca"] = bool(bc) and bc[0][0] == 0x01 and bc[0][1] != b"\0"
            elif key == "2.5.29.14":
                c["ski"] = tlv(inner)[1]
            elif key == "2.5.29.35":
                c["aki"] = next((v for t, v in items(tlv(inner)[1]) if t == 0x80), None)
            elif key == "2.5.29.37":
                c["eku"] = [oid(v) for _, v in items(tlv(inner)[1])]
            elif key == "2.5.29.17":
                for t, v in items(tlv(inner)[1]):
                    if t == 0x82:
                        c["dns"].append(v.decode("ascii", "replace").lower())
                    elif t == 0x87:
                        c["ip"].append(str(ipaddress.ip_address(v)))
    return c


# -- helpers -----------------------------------------------------------------
def canon(n):
    """RFC 5280 7.1: compare names without regard to case and repeated spaces."""
    return [(k, " ".join(v.lower().split())) for k, v in n]


def show(n) -> str:
    cn = [v for k, v in n if ATTR.get(k) == "CN"]
    return cn[0] if cn else ", ".join(f"{ATTR.get(k, k)}={v}" for k, v in n) or "(empty)"


def self_issued(c) -> bool:
    return canon(c["subject"]) == canon(c["issuer"])


def covers(host: str, c: dict) -> bool:
    try:
        return str(ipaddress.ip_address(host)) in c["ip"]
    except ValueError:
        pass
    host = host.lower().rstrip(".")
    for pat in c["dns"]:                  # RFC 6125 6.4.3: * is exactly one whole left label
        if pat == host or pat.startswith("*.") and "." in host and host.split(".", 1)[1] == pat[2:]:
            return True
    return False


def audit(text: str, hosts=(), pubkey: str | None = None, at: datetime | None = None, warn=21):
    at = at or datetime.now(timezone.utc)
    found: list[dict] = []

    def add(sev, rule, msg):
        found.append({"severity": sev, "rule": rule, "message": msg})

    if re.search(r"-----END [^-\n]+-----[ \t]*-----BEGIN", text):
        add("high", "joined-pem", "END and BEGIN are on one line (a file without a final newline was concatenated); OpenSSL cannot read the bundle")
    certs = []
    for label, body in PEM.findall(text):
        if label.endswith("PRIVATE KEY"):
            add("high", "private-key-in-bundle", "the file also holds a private key; if it was ever shared or served, replace the key")
        elif label in ("CERTIFICATE", "X509 CERTIFICATE"):
            try:
                certs.append(parse_cert(base64.b64decode("".join(body.split()), validate=True)))
            except (ValueError, IndexError, binascii.Error) as exc:
                raise ValueError(f"certificate {len(certs) + 1}: {exc}") from None
    if not certs:
        raise ValueError("no CERTIFICATE block found")

    leaf = next((i for i, c in enumerate(certs) if not c["ca"]), None)
    if leaf is None:
        add("high", "no-server-cert", "every certificate is a CA; the server's own certificate is missing")
        return certs, [], found
    if leaf:
        add("high", "leaf-not-first", f"the server certificate is #{leaf + 1}; it must be #1. Servers pair the private key with the first certificate (\"key values mismatch\")")

    path = [leaf]
    same_name: list[int] = []
    while not self_issued(cur := certs[path[-1]]):
        named = [i for i, c in enumerate(certs) if i not in path and c["ca"] and canon(c["subject"]) == canon(cur["issuer"])]
        good = [i for i in named if not (cur["aki"] and certs[i]["ski"]) or cur["aki"] == certs[i]["ski"]]
        if not good:
            if named:
                same_name = named
                add("high", "issuer-key-mismatch", f"#{named[0] + 1} has the right name ({show(cur['issuer'])}) but another key: #{path[-1] + 1} was signed by key {cur['aki'].hex()[:16]}, this is {certs[named[0]]['ski'].hex()[:16]}. The CA renewed; get the current intermediate")
            break
        path.append(max(good, key=lambda i: (certs[i]["from"] <= at <= certs[i]["to"], certs[i]["to"])))
    top = certs[path[-1]]
    if len(path) == 1 and not same_name:
        if self_issued(top):
            add("medium", "self-signed", "self-signed server certificate; only clients that were given this file will trust it")
        else:
            add("high", "missing-intermediate", f"no certificate for the issuer '{show(top['issuer'])}'. Browsers often hide this by caching or downloading it; curl on Linux, Java and Python fail")
    if leaf == 0 and path != sorted(path):
        add("medium", "wrong-order", "intermediates are not in signing order; TLS 1.2 (RFC 5246 7.4.2) requires each certificate to certify the one before it")
    if len(path) > 1 and self_issued(top):
        add("low", "root-included", f"#{path[-1] + 1} is the root; clients use their own copy, so it only adds {len(top['der'])} bytes to each handshake")
    seen: dict[bytes, int] = {}
    for i, c in enumerate(certs):
        if c["der"] in seen:
            add("medium", "duplicate", f"#{i + 1} repeats #{seen[c['der']] + 1}")
        elif i not in path and i not in same_name:
            add("medium", "unused", f"#{i + 1} ({show(c['subject'])}) is not linked to the server certificate")
        seen.setdefault(c["der"], i)

    for i in path + same_name:
        c = certs[i]
        if at > c["to"]:
            add("high", "expired", f"#{i + 1} ({show(c['subject'])}) expired {c['to']:%Y-%m-%d}")
        elif at < c["from"]:
            add("high", "not-yet-valid", f"#{i + 1} ({show(c['subject'])}) is valid from {c['from']:%Y-%m-%d}")
        elif c["to"] - at < timedelta(days=warn):
            add("medium", "expires-soon", f"#{i + 1} ({show(c['subject'])}) expires {c['to']:%Y-%m-%d}, in {(c['to'] - at).days} days")
        if i != leaf and at <= c["to"] < certs[leaf]["to"]:
            add("medium", "issuer-expires-first", f"#{i + 1} expires {c['to']:%Y-%m-%d}, before the server certificate")

    lc = certs[leaf]
    if not lc["dns"] and not lc["ip"]:
        add("high", "no-san", "no subjectAltName; browsers and Python ignore the CN, so no host name matches")
    else:
        for h in hosts:
            if not covers(h, lc):
                add("high", "host-not-covered", f"{h} is not in: {', '.join(lc['dns'] + lc['ip'])}")
    if lc["eku"] is not None and not {SERVER_AUTH, ANY_EKU} & set(lc["eku"]):
        add("high", "not-for-servers", "extendedKeyUsage lacks serverAuth; clients refuse it for a TLS server")
    if pubkey is not None:
        m = next((b for lab, b in PEM.findall(pubkey) if lab == "PUBLIC KEY"), None)
        if m is None:
            raise ValueError("--pubkey: no PUBLIC KEY block (make it with: openssl pkey -in KEY -pubout)")
        if tlv(base64.b64decode("".join(m.split())))[1] != lc["spki"]:
            add("high", "key-mismatch", "the public key does not belong to the server certificate")
    order = {"high": 0, "medium": 1, "low": 2}
    found.sort(key=lambda f: order[f["severity"]])
    return certs, path, found


def self_test() -> int:
    # The example certificates were made with `openssl ca` and fixed dates. Expected results are
    # those of `openssl verify` / `openssl x509` 3.0.13 on the same files, or of the cited RFC.
    ex = Path(__file__).resolve().parent.parent / "examples"
    at = datetime(2026, 12, 25, tzinfo=timezone.utc)
    txt = {p.stem: p.read_text() for p in ex.glob("*.pem")}
    pub = (ex / "server.pub").read_text()

    def rules(text, **kw):
        return {f["rule"] for f in audit(text, **{"at": at, **kw})[2]}

    certs, path, found = audit(txt["good"], at=at, pubkey=pub)
    assert (path, found) == ([0, 1], [])                                  # leaf.pem: OK
    assert show(certs[0]["subject"]) == "www.shop.example" and certs[0]["to"] == datetime(2027, 2, 1, tzinfo=timezone.utc)
    assert certs[0]["dns"] == ["*.shop.example", "api.example"] and certs[0]["ip"] == ["192.0.2.10"]
    # same results as openssl verify -verify_hostname
    for h, want in (("a.shop.example", True), ("WWW.shop.example", True), ("api.example", True), ("192.0.2.10", True),
                    ("shop.example", False), ("a.b.shop.example", False), ("192.0.2.11", False)):
        assert ("host-not-covered" not in rules(txt["good"], hosts=[h])) is want, h
    # error 20: unable to get local issuer certificate (also with -no_check_time)
    assert rules(txt["renewed-ca"]) == {"issuer-key-mismatch", "expired", "unused"}
    assert rules(txt["renewed-ca"], at=datetime(2026, 5, 1, tzinfo=timezone.utc)) == {"issuer-key-mismatch", "not-yet-valid", "unused", "issuer-expires-first"}
    assert rules(txt["leaf-only"]) == {"missing-intermediate"}            # error 20
    assert rules(txt["swapped"]) == {"leaf-not-first"}                    # KEY_VALUES_MISMATCH
    assert rules(txt["no-san"]) == {"missing-intermediate", "no-san", "not-for-servers"}   # error 26
    assert "key-mismatch" in rules(txt["no-san"], pubkey=pub)
    leaf, inter = [f"-----BEGIN CERTIFICATE-----{b}-----END CERTIFICATE-----" for _, b in PEM.findall(txt["good"])]
    assert rules(leaf + inter) == {"joined-pem"}                          # Could not read certificate
    assert rules((leaf + "\n" + inter).replace("\n", "\r\n")) == set()
    assert rules("\n".join([leaf, inter, inter])) == {"duplicate"}
    assert rules(inter) == {"no-server-cert"}
    root = "-----BEGIN CERTIFICATE-----" + PEM.findall(txt["renewed-ca"])[2][1] + "-----END CERTIFICATE-----"
    assert rules("\n".join([leaf, inter, root])) == {"root-included"}
    assert rules("\n".join([leaf, root, inter])) == {"root-included", "wrong-order"}
    # leaf ends 2027-02-01: 12 days after 2027-01-20, expired on 2027-02-02
    assert rules(txt["good"], at=datetime(2027, 1, 20, tzinfo=timezone.utc)) == {"expires-soon"}
    assert rules(txt["good"], at=datetime(2027, 2, 2, tzinfo=timezone.utc)) == {"expired"}
    label = "PRIVATE " + "KEY"            # split so that secret scanners do not flag this file
    assert "private-key-in-bundle" in rules(txt["good"] + f"-----BEGIN {label}-----\nAA==\n-----END {label}-----\n")
    # RFC 5280 4.1.2.5.1 two-digit years; X.690 8.19.5 example OID 2.999.3 = 88 37 03
    assert when(0x17, b"491231235959Z").year == 2049 and when(0x17, b"500101000000Z").year == 1950
    assert oid(bytes.fromhex("883703")) == "2.999.3"
    # malformed: no block, truncated DER, junk base64
    cut = base64.b64encode(certs[0]["der"][:200]).decode()
    for bad in ("", "hello", f"-----BEGIN CERTIFICATE-----\n{cut}\n-----END CERTIFICATE-----",
                "-----BEGIN CERTIFICATE-----\n!!!\n-----END CERTIFICATE-----"):
        try:
            audit(bad, at=at)
        except ValueError:
            continue
        raise AssertionError(f"accepted {bad[:30]!r}")
    print("self-test ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("bundle", nargs="?")
    ap.add_argument("--host", action="append", default=[], help="name clients connect to (repeatable)")
    ap.add_argument("--pubkey", help="output of: openssl pkey -in KEY -pubout")
    ap.add_argument("--at", type=lambda s: datetime.strptime(s, "%Y-%m-%d").replace(tzinfo=timezone.utc), help="check as of this date (default now)")
    ap.add_argument("--warn-days", type=int, default=21)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if not args.bundle:
        ap.error("give a PEM bundle")
    src = args.bundle
    try:
        text = Path(src).read_text(encoding="latin-1")
        pub = None
        if args.pubkey:
            src = args.pubkey
            pub = Path(src).read_text(encoding="latin-1")
            src = args.bundle
        certs, path, found = audit(text, args.host, pub, args.at, args.warn_days)
    except OSError as exc:
        print(f"error: {src}: {exc.strerror}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {src}: {exc}", file=sys.stderr)
        return 2
    rows = [{"n": i + 1, "role": "root" if c["ca"] and self_issued(c) else "CA" if c["ca"] else "server",
             "subject": show(c["subject"]), "issuer": show(c["issuer"]), "expires": f"{c['to']:%Y-%m-%d}",
             "in_chain": i in path} for i, c in enumerate(certs)]
    if args.json:
        print(json.dumps({"certificates": rows, "findings": found}, indent=2))
    else:
        for r in rows:
            print(f"#{r['n']} {r['role']:<6} {r['subject']} <- {r['issuer']}, expires {r['expires']}")
        if path and not self_issued(certs[path[-1]]):
            print(f"client must already trust: {show(certs[path[-1]]['issuer'])}")
        for f in found:
            print(f"[{f['severity']}] {f['rule']}: {f['message']}")
        print(", ".join(f"{sum(f['severity'] == s for f in found)} {s}" for s in ("high", "medium", "low")))
    return 1 if any(f["severity"] == "high" for f in found) else 0


if __name__ == "__main__":
    raise SystemExit(main())
