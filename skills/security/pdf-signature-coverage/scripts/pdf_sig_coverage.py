#!/usr/bin/env python3
"""Show which bytes of a PDF each signature covers, and what was changed after it.

Usage: pdf_sig_coverage.py [--extract DIR] [--json] FILE.pdf

Checks coverage and digests only. The cryptographic check and the trust in the
certificate need openssl; --extract writes the files for it.
Exit: 0 no error finding, 1 error finding(s), 2 unreadable input or no signature.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import zlib
from pathlib import Path

WS = b"\0\t\n\f\r "
DELIM = b"()<>[]{}/%"
OBJ = re.compile(rb"(?<!\d)(\d{1,10})[\0\t\n\f\r ]+(\d{1,5})[\0\t\n\f\r ]+obj(?![A-Za-z])")
REF = re.compile(rb"(\d{1,10})[\0\t\n\f\r ]+(\d{1,5})[\0\t\n\f\r ]+R(?![A-Za-z0-9])")
ESC = {110: 10, 114: 13, 116: 9, 98: 8, 102: 12}
HASHES = {"1.3.14.3.2.26": "sha1", "2.16.840.1.101.3.4.2.1": "sha256", "2.16.840.1.101.3.4.2.2": "sha384",
          "2.16.840.1.101.3.4.2.3": "sha512", "2.16.840.1.101.3.4.2.4": "sha224", "1.2.840.113549.2.5": "md5",
          "2.16.840.1.101.3.4.2.8": "sha3_256", "2.16.840.1.101.3.4.2.9": "sha3_384", "2.16.840.1.101.3.4.2.10": "sha3_512"}
MESSAGE_DIGEST = "1.2.840.113549.1.9.4"
TIMESTAMP_TOKEN = "1.2.840.113549.1.9.16.2.14"


# --- PDF objects -----------------------------------------------------------

class Bad(ValueError):
    pass


class Name(str):
    pass


class Ref(tuple):
    pass


class Hex(bytes):
    start = end = -1            # file offsets of "<" and of the byte after ">"


def skip(d: bytes, p: int) -> int:
    while p < len(d):
        if d[p] in WS:
            p += 1
        elif d[p] == 37:        # % comment
            while p < len(d) and d[p] not in b"\r\n":
                p += 1
        else:
            break
    return p


def literal(d: bytes, p: int) -> tuple[bytes, int]:
    out, depth, p = bytearray(), 1, p + 1
    while p < len(d):
        c = d[p]
        if c == 92 and p + 1 < len(d):
            p += 1
            c = d[p]
            octal = re.compile(rb"[0-7]{1,3}").match(d, p)
            if octal:
                out.append(int(octal[0], 8) & 255)
                p = octal.end()
                continue
            if c == 13 and d[p + 1:p + 2] == b"\n":
                p += 1
            if c not in b"\r\n":
                out.append(ESC.get(c, c))
            p += 1
            continue
        depth += (c == 40) - (c == 41)
        p += 1
        if not depth:
            return bytes(out), p
        out.append(c)
    raise Bad("string without end")


def parse(d: bytes, p: int, level: int = 0):
    """One PDF object at p -> (value, position after it)."""
    p = skip(d, p)
    if p >= len(d) or level > 60:
        raise Bad("object without end")
    two, c = d[p:p + 2], d[p]
    if two == b"<<":
        out, p = {}, p + 2
        while True:
            p = skip(d, p)
            if d[p:p + 2] == b">>":
                return out, p + 2
            key, p = parse(d, p, level + 1)
            if not isinstance(key, Name):
                raise Bad("dictionary key is not a name")
            out[str(key)], p = parse(d, p, level + 1)
    if c == 91:                 # [
        out, p = [], p + 1
        while True:
            p = skip(d, p)
            if d[p:p + 1] == b"]":
                return out, p + 1
            v, p = parse(d, p, level + 1)
            out.append(v)
    if c == 40:
        return literal(d, p)
    if c == 60:                 # <hex>
        end = d.find(b">", p)
        digits = bytes(x for x in d[p + 1:end] if x not in WS)
        if end < 0 or not re.fullmatch(rb"[0-9A-Fa-f]*", digits):
            raise Bad("bad hex string")
        v = Hex(bytes.fromhex((digits + b"0" * (len(digits) % 2)).decode()))
        v.start, v.end = p, end + 1
        return v, end + 1
    m = REF.match(d, p)
    if m:
        return Ref((int(m[1]), int(m[2]))), m.end()
    q = p + 1
    while q < len(d) and d[q] not in WS and d[q] not in DELIM:
        q += 1
    word = d[p:q]
    if c == 47:
        raw = re.sub(rb"#([0-9A-Fa-f]{2})", lambda m: bytes([int(m[1], 16)]), word[1:])
        return Name(raw.decode("latin-1")), q
    if c in b")]>{}":
        raise Bad("unexpected delimiter")
    try:
        return (float(word) if b"." in word else int(word)), q
    except ValueError:
        if word in (b"true", b"false", b"null"):
            return {b"true": True, b"false": False, b"null": None}[word], q
        raise Bad("unknown token") from None


class Obj:
    def __init__(self, num, pos, value, stream=None):
        self.num, self.pos, self.value, self.stream = num, pos, value, stream

    @property
    def d(self) -> dict:
        return self.value if isinstance(self.value, dict) else {}


def scan(data: bytes) -> tuple[list[Obj], int]:
    """All object definitions in file order, old and new ones, and the number of unreadable containers."""
    out, p, unread = [], 0, 0
    while m := OBJ.search(data, p):
        try:
            value, p = parse(data, m.end())
        except Bad:
            p = m.end()
            continue
        obj = Obj(int(m[1]), m.start(), value)
        out.append(obj)
        q = skip(data, p)
        if isinstance(value, dict) and data[q:q + 6] == b"stream":
            q += 6
            q += 2 if data[q:q + 2] == b"\r\n" else 1
            n = value.get("Length")
            end = q + n if type(n) is int and n >= 0 and data[q + n:q + n + 12].lstrip(WS).startswith(b"endstream") else data.find(b"endstream", q)
            end = len(data) if end < 0 else end
            obj.stream, p = data[q:end], end
            if value.get("Type") == "ObjStm":
                try:
                    raw = zlib.decompressobj().decompress(obj.stream) if value.get("Filter") in ("FlateDecode", ["FlateDecode"]) else obj.stream
                    head = [int(x) for x in raw[:value["First"]].split()]
                    for num, off in zip(head[::2], head[1::2]):
                        inner, _ = parse(raw, value["First"] + off)
                        out.append(Obj(num, m.start(), inner))
                except (zlib.error, ValueError, KeyError, TypeError):
                    unread += 1
    return out, unread


# --- CMS (DER, and BER with indefinite length) -------------------------------

def tlv(d: bytes, p: int, level: int = 0):
    """-> (tag, content start, content end, end)"""
    if p + 2 > len(d) or level > 40:
        raise Bad("CMS ends early")
    tag, n, q = d[p], d[p + 1], p + 2
    if n == 0x80:
        e = q
        while d[e:e + 2] != b"\0\0":
            e = tlv(d, e, level + 1)[3]
        return tag, q, e, e + 2
    if n > 0x80:
        k = n & 127
        n, q = int.from_bytes(d[q:q + k], "big"), q + k
    if q + n > len(d):
        raise Bad("CMS ends early")
    return tag, q, q + n, q + n


def kids(d: bytes, t) -> list:
    out, p = [], t[1]
    while p < t[2]:
        out.append(tlv(d, p))
        p = out[-1][3]
    return out


def octets(d: bytes, t) -> bytes:
    return b"".join(octets(d, k) for k in kids(d, t)) if t[0] & 32 else d[t[1]:t[2]]


def oid(d: bytes, t) -> str:
    arcs, v = [], 0
    for b in d[t[1]:t[2]]:
        v = v << 7 | b & 127
        if not b & 128:
            arcs.append(v)
            v = 0
    if not arcs:
        return ""
    first = min(arcs[0] // 40, 2)
    return ".".join(map(str, [first, arcs[0] - 40 * first, *arcs[1:]]))


def cms_info(c: bytes) -> dict:
    """What the CMS says about digest, signer and time stamp. Nothing here is verified."""
    top = tlv(c, 0)
    info = {"length": top[3], "hash": None, "digest": None, "econtent": None, "signer": None, "timestamp": False}
    if top[0] != 0x30:
        raise Bad("not a CMS structure")
    signed = kids(c, kids(c, kids(c, top)[1])[0])
    encap = kids(c, signed[2])
    if len(encap) > 1:
        info["econtent"] = octets(c, kids(c, encap[1])[0])
    si = kids(c, kids(c, signed[-1])[0])
    alg = oid(c, kids(c, si[2])[0])
    info["hash"] = HASHES.get(alg, alg)
    for part in si[3:]:
        if part[0] in (0xA0, 0xA1):
            for attr in kids(c, part):
                key, vals = kids(c, attr)[:2]
                if part[0] == 0xA0 and oid(c, key) == MESSAGE_DIGEST:
                    info["digest"] = octets(c, kids(c, vals)[0])
                if part[0] == 0xA1 and oid(c, key) == TIMESTAMP_TOKEN:
                    info["timestamp"] = True
    raw = lambda t: c[t[1]:t[2]]
    if si[1][0] == 0x30:                                # issuer and serial; a serial alone is not unique
        want = tuple(map(raw, kids(c, si[1])[:2]))
    else:                                               # subjectKeyIdentifier extension
        want = b"\x06\x03\x55\x1d\x0e\x04" + bytes([si[1][2] - si[1][1] + 2, 4, si[1][2] - si[1][1]]) + raw(si[1])
    for part in signed[3:-1]:
        for cert in kids(c, part) if part[0] == 0xA0 else []:
            tbs = [k for k in kids(c, kids(c, cert)[0]) if k[0] != 0xA0]
            if (raw(tbs[2]), raw(tbs[0])) != want if isinstance(want, tuple) else want not in raw(cert):
                continue
            names = {}
            for rdn in kids(c, tbs[4]):
                for atv in kids(c, rdn):
                    k, v = kids(c, atv)
                    names[oid(c, k)] = c[v[1]:v[2]].decode("utf-16-be" if v[0] == 0x1E else "utf-8", "replace")
            info["signer"] = info["signer"] or names.get("2.5.4.3") or names.get("2.5.4.10")
    return info


def digest_check(sub: str, info: dict, signed: bytes) -> tuple[str, bool | None]:
    """-> (text, True match / False mismatch / None not checked)"""
    name, want, algo = info["hash"], info["digest"], info["hash"]
    if sub == "ETSI.RFC3161" and info["econtent"]:
        tst = info["econtent"]                          # TSTInfo: version, policy, messageImprint
        imprint = kids(tst, kids(tst, tlv(tst, 0))[2])
        algo = oid(tst, kids(tst, imprint[0])[0])
        algo, want = HASHES.get(algo, algo), octets(tst, imprint[1])
    elif sub == "adbe.pkcs7.sha1" and info["econtent"]:
        algo, want = "sha1", info["econtent"]
    if want is None or algo not in hashlib.algorithms_available:
        return f"not checked ({name}, no digest attribute)" if want is None else f"not checked (unknown hash {algo})", None
    ok = hashlib.new(algo, signed).digest() == want
    return f"{algo} {'matches the covered bytes' if ok else 'DOES NOT MATCH the covered bytes'}", ok


# --- changes after a signature ------------------------------------------------

def without(d: dict, *keys: str) -> dict:
    return {k: v for k, v in d.items() if k not in keys}


def kind(o: Obj, content: set[int], annots: set[int], fonts: set[int]) -> str:
    d, t, sub = o.d, o.d.get("Type"), o.d.get("Subtype")
    if "ByteRange" in d:
        return "time stamp" if t == "DocTimeStamp" else "signature"
    if t in ("Page", "Pages", "Catalog", "Font", "FontDescriptor", "Metadata", "DSS", "VRI"):
        return {"Page": "page", "Pages": "page tree", "Catalog": "catalog", "FontDescriptor": "font", "Font": "font",
                "Metadata": "metadata", "DSS": "validation data", "VRI": "validation data"}[t]
    if o.num in content:
        return "page content"
    if d.get("FT") == "Sig":
        return "signature field"
    if "FT" in d or sub == "Widget":
        return "form field"
    if t == "Annot" or o.stream is None and "Rect" in d and sub:
        return f"annotation {sub}"
    if sub in ("Form", "Image"):
        return "XObject"
    if o.num in fonts:
        return "font"
    if "Fields" in d:
        return "form"
    if "Certs" in d or "VRI" in d or "OCSPs" in d:
        return "validation data"
    if "Producer" in d or "ModDate" in d:
        return "document info"
    return "annotation list" if o.num in annots else "other object"


def refs(v) -> list[int]:
    if isinstance(v, Ref):
        return [v[0]]
    return [n for x in v for n in refs(x)] if isinstance(v, list) else []


def all_refs(v) -> set[int]:
    if isinstance(v, dict):
        return {n for x in v.values() for n in all_refs(x)}
    return {n for x in v for n in all_refs(x)} if isinstance(v, list) else set(refs(v))


def changes(objs: list[Obj], end: int, data: bytes, p_level: int | None) -> list[dict]:
    """Objects defined after `end`, compared with the last definition before it."""
    before = {o.num: o for o in objs if o.pos < end}
    after = {o.num: o for o in objs if o.pos >= end and o.d.get("Type") not in ("XRef", "ObjStm")}
    pages = [o for o in objs if o.d.get("Type") == "Page"]
    content = {n for o in pages for n in refs(o.d.get("Contents"))}
    content |= {n for o in objs if o.num in content for n in refs(o.value)}         # /Contents -> array -> streams
    annots = {n for o in pages for n in refs(o.d.get("Annots"))}
    fonts = {n for o in objs if o.d.get("Type") in ("Font", "FontDescriptor") for n in all_refs(o.value)}
    out = []
    for num, new in sorted(after.items()):
        old = before.get(num)
        if old and old.value == new.value and old.stream == new.stream:
            continue
        what, sev, note = kind(new, content, annots, fonts), "ok", ""
        was = kind(old, content, annots, fonts) if old else what
        if old and was == "signature" or was == "signature field" and old and old.d.get("V") not in (None, new.d.get("V")):
            sev, note = "error", "a signature that existed was replaced"
        elif old and "page content" in (what, was):
            sev, note = "error", "the page shows something else than what was signed"
        elif old and "page" in (what, was):
            keys = sorted(k for k in {*old.d, *new.d} - {"Annots"} if old.d.get(k) != new.d.get(k))
            if keys:
                sev, note = "error", "changed: " + ", ".join("/" + k for k in keys)
            else:
                note = "only /Annots"
        elif old and "catalog" in (what, was):
            skip_keys = ("DSS", "AcroForm", "Extensions", "Perms", "Version", "Metadata")
            a, b = without(old.d, *skip_keys), without(new.d, *skip_keys)
            if a != b:
                sev, note = "warning", "changed: " + ", ".join("/" + k for k in sorted({*a, *b}) if a.get(k) != b.get(k))
        elif old and what in ("page tree", "font", "XObject"):
            sev, note = "error", "can change what the pages show"
            users = [o for o in before.values() if num in all_refs(o.value)]
            if what == "XObject" and users and all(o.d.get("Subtype") == "Widget" for o in users):
                sev, note = "warning", "the look of a form or signature field"
        elif what == "signature field":
            box = new.d.get("Rect")
            if old and old.d.get("Rect") != box:
                sev, note = "warning", f"moved or resized to {box}"
            elif not old and box and len(set(box[::2])) > 1:
                note = f"visible at {box}"
        elif old and what == "form":
            keys = sorted(k for k in {*old.d, *new.d} - {"Fields", "SigFlags", "DR", "DA"} if old.d.get(k) != new.d.get(k))
            if keys:
                sev, note = "warning", "changed: " + ", ".join("/" + k for k in keys)
        elif what == "form field" or what.startswith("annotation ") and what != "annotation list":
            sev = "warning"
            note = "drawn on top of the page, can hide text" if what != "form field" else "a form value or its look"
        elif old and what == "other object":
            sev, note = "warning", "unknown role, look at it"
        if sev == "warning" and (p_level == 1 or p_level == 2 and what.startswith("annotation ")):
            sev, note = "error", note + f"; the certification forbids it (/P {p_level})"
        out.append({"object": num, "change": "changed" if old else "added", "kind": what, "severity": sev, "note": note})
    # an update can switch to an object version that lies hidden in the signed part
    for m in re.finditer(rb"(?<!start)xref[\0\t\n\f\r ]+((?:\d+ \d+[ \r\n]+(?:\d{10} \d{5} [nf][ \r\n]+)*)+)", data[end:]):
        num = 0
        for line in re.finditer(rb"(\d{10}) \d{5} ([nf])|(\d+) (\d+)", m[1]):
            if line[3]:
                num = int(line[3])
                continue
            off = int(line[1])
            old = before.get(num)
            if line[2] == b"n" and off < end and old and any(o.num == num and o.pos == off for o in objs) and old.pos != off:
                out.append({"object": num, "change": "switched", "kind": kind(old, content, annots, fonts), "severity": "error",
                            "note": f"the new xref points to another version at byte {off}, inside the signed part"})
            num += 1
    return out


# --- report ------------------------------------------------------------------

def sig_dicts(v):
    if isinstance(v, dict):
        if "ByteRange" in v and "Contents" in v:
            yield v
        else:
            for x in v.values():
                yield from sig_dicts(x)
    elif isinstance(v, list):
        for x in v:
            yield from sig_dicts(x)


def text(v) -> str:
    if not isinstance(v, bytes):
        return ""
    s = v[2:].decode("utf-16-be", "replace") if v[:2] == b"\xfe\xff" else v.decode("utf-8", "replace")
    return "".join(ch if ch.isprintable() else "?" for ch in s)


def analyse(data: bytes) -> tuple[list[dict], list[str]]:
    objs, unread = scan(data)
    notes = []
    if any("Encrypt" in o.d for o in objs) or re.search(rb"/Encrypt[\0\t\n\f\r ]+\d+ \d+ R", data):
        notes.append("the file is encrypted: names and compressed objects cannot be read, the list of changes is incomplete")
    elif unread:
        notes.append(f"{unread} object stream(s) could not be read, the list of changes is incomplete")
    fields = {}
    for o in objs:
        if o.d.get("FT") == "Sig":
            fields[refs(o.d["V"])[0] if refs(o.d.get("V")) else (o.num, "empty")] = text(o.d.get("T"))
    signed_names = {v for k, v in fields.items() if not isinstance(k, tuple)}
    empty = sorted({v for k, v in fields.items() if isinstance(k, tuple)} - signed_names)
    if empty:
        notes.append("signature field without a signature: " + ", ".join(empty))
    eof = len(data.rstrip(WS))
    sigs = []
    for o in objs:
        for d in sig_dicts(o.value):
            s = {"object": o.num, "field": fields.get(o.num, ""), "subfilter": str(d.get("SubFilter", "")), "signer": None,
                 "claimed_time": text(d.get("M")), "timestamp": False, "byte_range": d["ByteRange"], "covered_to": 0,
                 "size": len(data), "digest": "not checked", "certifies": None, "changes": [], "findings": []}
            sigs.append(s)
            bad = lambda rule, msg, sev="error": s["findings"].append({"severity": sev, "rule": rule, "message": msg})
            for r in d.get("Reference") or []:
                if isinstance(r, dict) and r.get("TransformMethod") == "DocMDP":
                    prm = r.get("TransformParams")
                    s["certifies"] = prm.get("P", 2) if isinstance(prm, dict) else 2
            br, con = d["ByteRange"], d["Contents"]
            if not (isinstance(br, list) and len(br) == 4 and all(type(x) is int and x >= 0 for x in br)):
                bad("byte-range", f"/ByteRange must be 4 positive numbers, found {br}")
                continue
            a, b, c, e = br
            end = s["covered_to"] = c + e
            if a != 0:
                bad("byte-range", f"does not start at byte 0: the first {a} bytes are not signed")
            if a + b > c or end > len(data):
                bad("byte-range", "the ranges overlap or go past the end of the file")
                continue
            if not isinstance(con, Hex) or (con.start, con.end) != (a + b, c):
                where = f"{con.start}..{con.end}" if isinstance(con, Hex) and con.start >= 0 else "not a hex string"
                bad("gap", f"unsigned bytes {a + b}..{c} are not exactly the /Contents value ({where}): text can be hidden there")
            signed = data[a:a + b] + data[c:end]
            s["_signed"] = signed
            if not isinstance(con, bytes) or not con.strip(b"\0"):
                bad("empty", "/Contents has only zeros: the file was prepared for a signature, but not signed")
                continue
            try:
                info = cms_info(con)
                s["signer"], s["timestamp"] = info["signer"], info["timestamp"] or s["subfilter"] == "ETSI.RFC3161"
                s["_cms"] = con[:info["length"]]
                s["digest"], ok = digest_check(s["subfilter"], info, signed)
                if ok is False:
                    bad("digest", "the covered bytes were changed after signing")
                if info["hash"] in ("sha1", "md5"):
                    bad("weak-hash", f"{info['hash']} is not collision resistant", "warning")
            except (Bad, IndexError):
                s["digest"] = f"not checked (/Contents is not CMS, {s['subfilter'] or 'no /SubFilter'})"
            if end < eof:
                s["changes"] = changes(objs, end, data, s["certifies"])
                if not data[:end].rstrip(WS).endswith(b"%%EOF"):
                    bad("boundary", "the covered part does not end at %%EOF, so it is not a complete PDF revision")
    sigs.sort(key=lambda s: s["covered_to"])
    if sigs and not any(s["covered_to"] >= eof for s in sigs):
        notes.append(f"no signature covers the last {eof - max(s['covered_to'] for s in sigs)} bytes of the file")
    return sigs, notes


def errors(sigs: list[dict]) -> int:
    return sum(x["severity"] == "error" for s in sigs for x in s["findings"] + s["changes"])


def report(path: str, sigs: list[dict], notes: list[str]) -> None:
    for i, s in enumerate(sigs, 1):
        who = s["signer"] or "signer unknown"
        print(f"signature {i}: {who} (object {s['object']}{', field ' + s['field'] if s['field'] else ''}, {s['subfilter'] or 'no /SubFilter'})")
        rest = s["size"] - s["covered_to"]
        print(f"    covers: bytes 0..{s['covered_to']} of {s['size']}" + (f", {rest} bytes were added later" if s["changes"] or rest > 2 else ", the whole file"))
        print(f"    digest: {s['digest']}")
        print(f"    time: {s['claimed_time'] or 'none'} " + ("(has a time stamp token)" if s["timestamp"] else "(clock of the signer, no time stamp)"))
        if s["certifies"]:
            print(f"    certifies the document, allowed later: {({1: 'nothing', 2: 'form values, signatures', 3: 'form values, signatures, annotations'}).get(s['certifies'], '?')}")
        for f in s["findings"]:
            print(f"    [{f['severity']}] {f['rule']}: {f['message']}")
        for change in ("changed", "added"):
            ok = [f"{c['object']} {c['kind']}" + (f" ({c['note']})" if c["note"] else "") for c in s["changes"] if c["severity"] == "ok" and c["change"] == change]
            if ok:
                print(f"    later [ok] {change}: " + ", ".join(ok[:8]) + (f", and {len(ok) - 8} more" if len(ok) > 8 else ""))
        for c in s["changes"]:
            if c["severity"] == "ok":
                continue
            print(f"    later [{c['severity']}] {c['change']} object {c['object']}, {c['kind']}" + (f": {c['note']}" if c["note"] else ""))
    for n in notes:
        print(f"note: {n}")
    print(f"{path}: {len(sigs)} signatures, {errors(sigs)} errors")


def self_test() -> None:
    # hand-made file; digest by hashlib over slices cut here, not by the code under test
    def cms(digest: bytes) -> bytes:
        def t(tag, *b):
            body = b"".join(b)
            return bytes([tag]) + (bytes([len(body)]) if len(body) < 128 else bytes([0x81, len(body)])) + body
        sha256 = t(0x30, t(6, bytes.fromhex("608648016503040201")))          # 2.16.840.1.101.3.4.2.1
        p7 = lambda n: t(6, bytes.fromhex("2a864886f70d0107") + bytes([n]))
        attr = t(0x30, t(6, bytes.fromhex("2a864886f70d010904")), t(0x31, t(4, digest)))
        si = t(0x30, t(2, b"\1"), t(0x30, t(0x30), t(2, b"\5")), sha256, t(0xA0, attr), sha256, t(4, b"x"))
        return t(0x30, p7(2), t(0xA0, t(0x30, t(2, b"\1"), t(0x31, sha256), t(0x30, p7(1)), t(0x31, si))))

    head = (b"%%PDF-1.7\n1 0 obj <</Type/Catalog/Pages 2 0 R>> endobj\n2 0 obj <</Type/Pages/Kids[3 0 R]/Count 1>> endobj\n"
            b"3 0 obj <</Type/Page/Parent 2 0 R/Contents 4 0 R>> endobj\n4 0 obj <</Length 6>>\nstream\n(1) Tj\nendstream endobj\n"
            b"5 0 obj <</Type/Sig/SubFilter/adbe.pkcs7.detached/M(D:20260102030405Z)/ByteRange [0 %04d %04d %04d]/Contents ")
    tail = b">> endobj\ntrailer <</Root 1 0 R>>\n%%EOF\n"
    size = 2 * len(cms(bytes(32))) + 20
    n1 = len(head % (0, 0, 0))
    head %= (n1, n1 + size + 2, len(tail))
    good = head + b"<" + cms(hashlib.sha256(head + tail).digest()).hex().encode().ljust(size, b"0") + b">" + tail

    def one(data):
        sigs, _ = analyse(data)
        return sigs[0], [f["rule"] for f in sigs[0]["findings"]], {c["object"]: (c["kind"], c["severity"]) for c in sigs[0]["changes"]}

    s, rules, ch = one(good)
    assert (rules, ch, s["covered_to"]) == ([], {}, len(good)) and "matches" in s["digest"], s
    assert one(good.replace(b"(1) Tj", b"(9) Tj"))[1] == ["digest"]
    # new page content after the signature: digest stays right, coverage does not
    s, rules, ch = one(good + b"4 0 obj <</Length 6>>\nstream\n(9) Tj\nendstream endobj\n%%EOF\n")
    assert rules == [] and "matches" in s["digest"] and ch == {4: ("page content", "error")}, ch
    # edge: a page that only gets an annotation is fine, the annotation itself needs a look
    s, rules, ch = one(good + b"3 0 obj <</Type/Page/Parent 2 0 R/Contents 4 0 R/Annots[6 0 R]>> endobj\n"
                       b"6 0 obj <</Type/Annot/Subtype/FreeText/Rect[0 0 9 9]>> endobj\n%%EOF")
    assert ch == {3: ("page", "ok"), 6: ("annotation FreeText", "warning")}, ch
    # edge: two versions of the page content are signed, the update only switches the xref to the first one
    at = good.index(b"4 0 obj")
    two = good.replace(b"5 0 obj", b"4 0 obj <</Length 6>>\nstream\n(9) Tj\nendstream endobj\n5 0 obj")
    s, rules, ch = one(two + b"xref\n0 1\n0000000000 65535 f \n4 1\n%010d 00000 n \ntrailer <</Root 1 0 R>>\n%%%%EOF\n" % at)
    assert ch == {4: ("page content", "error")}, ch
    # edge: the gap is one byte wider than /Contents
    assert "gap" in one(good.replace(b"/ByteRange [0 %04d" % n1, b"/ByteRange [0 %04d" % (n1 - 1)))[1]
    assert one(good.replace(b"/ByteRange [0 ", b"/ByteRange [9 "))[1][0] == "byte-range"
    # edge: name escapes and nested strings; malformed: string without end
    assert parse(rb"<</A#42(a\(b(c)\051)/C<4>>>", 0)[0] == {"AB": b"a(b(c))", "C": b"@"}
    for junk in (b"(abc", b"<</A", b"[1 2", b"<zz>"):
        try:
            parse(junk, 0)
        except Bad:
            continue
        raise AssertionError(junk)
    assert analyse(b"%PDF-1.7\n5 0 obj <</ByteRange [0 1]/Contents <00>>> endobj")[0][0]["findings"][0]["rule"] == "byte-range"
    print("self-test ok")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pdf", nargs="?")
    ap.add_argument("--extract", metavar="DIR", help="write sigN.p7s, sigN.signed.bin and sigN.revision.pdf")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        self_test()
        return 0
    if not a.pdf:
        ap.error("a PDF file is needed")
    try:
        data = Path(a.pdf).read_bytes()
    except OSError as e:
        print(f"error: {a.pdf}: {e.strerror}", file=sys.stderr)
        return 2
    if b"%PDF-" not in data[:1024]:
        print(f"error: {a.pdf}: not a PDF file", file=sys.stderr)
        return 2
    sigs, notes = analyse(data)
    if not sigs:
        print(f"error: {a.pdf}: no signature found" + "".join(f"; {n}" for n in notes), file=sys.stderr)
        return 2
    if a.extract:
        try:
            out = Path(a.extract)
            out.mkdir(parents=True, exist_ok=True)
            for i, s in enumerate(sigs, 1):
                if "_cms" in s:
                    (out / f"sig{i}.p7s").write_bytes(s["_cms"])
                    (out / f"sig{i}.signed.bin").write_bytes(s["_signed"])
                    (out / f"sig{i}.revision.pdf").write_bytes(data[:s["covered_to"]])
        except OSError as e:
            print(f"error: {a.extract}: {e.strerror}", file=sys.stderr)
            return 2
    for s in sigs:
        s.pop("_cms", None), s.pop("_signed", None)
    if a.json:
        print(json.dumps({"file": a.pdf, "signatures": sigs, "notes": notes, "errors": errors(sigs)}, indent=2, default=repr))
    else:
        report(a.pdf, sigs, notes)
    return 1 if errors(sigs) else 0


if __name__ == "__main__":
    raise SystemExit(main())
