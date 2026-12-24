#!/usr/bin/env python3
"""Decode a candump log with a DBC file, and lint the DBC layout.

Usage: can_decode.py [--j1939] [--message NAME]... [--csv | --json] DBC [CANDUMP_LOG]

Exit: 0 no error finding, 1 error finding(s) in the DBC, 2 unreadable input.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import signal
import struct
import sys

COMMENT = re.compile(r'^\s*CM_\s[^"]*"(?:[^"\\]|\\.)*"\s*;', re.M | re.S)
NUM = r"[-+]?[\d.]+(?:[eE][-+]?\d+)?"
BO = re.compile(r"^\s*BO_\s+(\d+)\s+(\w+)\s*:\s*(\d+)")
SG = re.compile(rf'^\s*SG_\s+(\w+)\s*(M|m\d+M?)?\s*:\s*(\d+)\|(\d+)@([01])([+-])\s*\(\s*({NUM})\s*,\s*({NUM})\s*\)'
                rf'\s*\[\s*({NUM})\s*\|\s*({NUM})\s*\]\s*"([^"]*)"')
VAL = re.compile(r'^\s*VAL_\s+(\d+)\s+(\w+)\s+((?:-?\d+\s+"[^"]*"\s*)+);', re.M)
VALTYPE = re.compile(r"^\s*SIG_VALTYPE_\s+(\d+)\s+(\w+)\s*:?\s*([123])\s*;", re.M)
MULVAL = re.compile(r"^\s*SG_MUL_VAL_\s+(\d+)\s+(\w+)\s+(\w+)\s+([\d\s,-]+);", re.M)
LOG_L = re.compile(r"^\s*\((\d+\.\d+)\)\s+(\S+)\s+([0-9A-Fa-f]{3}|[0-9A-Fa-f]{8})#(#[0-9A-Fa-f])?((?:[0-9A-Fa-f]{2}\.?)*)(?:\s+[TR])?\s*$")
LOG_C = re.compile(r"^\s*(?:\((\d+\.\d+)\)\s+)?(\S+)\s+(?:(?:TX|RX)\s+\S+\s+\S*\s*)?([0-9A-Fa-f]{3}|[0-9A-Fa-f]{8})\s+\[\s*\d+\]\s*((?:[0-9A-Fa-f]{2}(?:\s+|$))*)")
EXT = 1 << 31
PARKED = "VECTOR__INDEPENDENT_SIG_MSG"      # not a message: editors keep unused signals here


class Dbc:
    def __init__(self, data: bytes):
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("cp1252", "replace")     # what most DBC editors write; matters for the degree sign
        text = COMMENT.sub(lambda m: "\n" * m[0].count("\n"), text)
        self.messages: dict[int, dict] = {}
        self.findings: list[dict] = []
        self.j1939 = bool(re.search(r'^\s*BA_\s+"ProtocolType"\s+"J1939"', text, re.M))
        msg = None
        for n, line in enumerate(text.splitlines(), 1):
            if m := BO.match(line):
                msg = {"id": int(m[1]), "name": m[2], "length": int(m[3]), "line": n, "signals": {}}
                if msg["name"] == PARKED:
                    continue
                if 0x7FF < msg["id"] < EXT:
                    self.add("error", "no-extended-flag", n, f"{m[2]}: id {msg['id']} is over 11 bits, but bit 31 is not set, so no frame matches; write {msg['id'] + EXT}")
                if msg["id"] in self.messages:
                    self.add("error", "duplicate-id", n, f"{m[2]} has the same id as {self.messages[msg['id']]['name']}; only the last one is used")
                self.messages[msg["id"]] = msg
            elif re.match(r"\s*SG_\s", line):
                m = SG.match(line)
                if not m or msg is None or int(m[4]) == 0:
                    self.add("error", "bad-signal", n, f"cannot read: {line.strip()[:70]}")
                    continue
                mux = m[2] or ""
                msg["signals"][m[1]] = {
                    "name": m[1], "line": n, "start": int(m[3]), "len": int(m[4]), "intel": m[5] == "1", "signed": m[6] == "-",
                    "factor": float(m[7]), "offset": float(m[8]), "min": float(m[9]), "max": float(m[10]), "unit": m[11],
                    "is_mux": mux.endswith("M"), "mux_by": None, "float": False, "labels": {},
                    "mux_ranges": [(int(mux.strip("mM")),) * 2] if mux.startswith("m") else []}
        for m in VAL.finditer(text):
            if s := self.signal(m[1], m[2]):
                s["labels"] = {int(k): v for k, v in re.findall(r'(-?\d+)\s+"([^"]*)"', m[3])}
        for m in VALTYPE.finditer(text):
            if s := self.signal(m[1], m[2]):
                s["float"] = m[3] in "12"
        for msg in self.messages.values():
            root = [s["name"] for s in msg["signals"].values() if s["is_mux"] and not s["mux_ranges"]]
            for s in msg["signals"].values():
                if s["mux_ranges"]:
                    s["mux_by"] = root[0] if root else None
        for m in MULVAL.finditer(text):
            if s := self.signal(m[1], m[2]):
                s["mux_by"] = m[3]
                s["mux_ranges"] = [(int(a), int(b)) for a, b in re.findall(r"(\d+)\s*-\s*(\d+)", m[4])]
        self.lint()

    def signal(self, mid, name):
        return self.messages.get(int(mid), {"signals": {}})["signals"].get(name)

    def add(self, sev, rule, line, msg):
        self.findings.append({"severity": sev, "rule": rule, "line": line, "message": msg})

    def lint(self):
        for msg in self.messages.values():
            used: list[tuple[dict, set]] = []
            for s in msg["signals"].values():
                where = f"{msg['name']}.{s['name']}"
                bits = cells(s)
                if s["float"] and s["len"] not in (16, 32, 64):
                    self.add("error", "bad-float", s["line"], f"{where} is a float with {s['len']} bits")
                    s["float"] = False
                if s["mux_ranges"] and s["mux_by"] not in msg["signals"]:
                    self.add("error", "no-multiplexor", s["line"], f"{where} is multiplexed, but the message has no signal marked M")
                    s["mux_ranges"] = []
                if max(bits) >= msg["length"] * 8:
                    hint = ""
                    if not s["intel"]:
                        hint = "; for @0 the start bit is the MOST significant bit"
                    self.add("error", "outside-message", s["line"], f"{where} needs byte {max(bits) // 8}, the message has {msg['length']} bytes{hint}")
                for other, taken in used:
                    if bits & taken and may_coexist(s, other, msg["signals"]):
                        hint = ", check the start bits: @0 counts from the most significant bit" if not (s["intel"] and other["intel"]) else ""
                        self.add("warning", "overlap", s["line"], f"{where} shares {len(bits & taken)} bits with {other['name']}{hint}")
                        break
                used.append((s, bits))
                if s["max"] > s["min"] and not s["float"]:
                    lo, hi = (-(1 << s["len"] - 1), (1 << s["len"] - 1) - 1) if s["signed"] else (0, (1 << s["len"]) - 1)
                    a, b = sorted((lo * s["factor"] + s["offset"], hi * s["factor"] + s["offset"]))
                    slack = abs(s["factor"])
                    if s["max"] > b + slack or s["min"] < a - slack:
                        self.add("warning", "range", s["line"], f"{where} declares [{s['min']:g}, {s['max']:g}], its bits can only hold [{a:g}, {b:g}]")
        self.findings.sort(key=lambda f: f["line"])


def cells(s: dict) -> set[int]:
    """Occupied bits as byte*8 + bit, bit 7 being the most significant in its byte."""
    if s["intel"]:
        return set(range(s["start"], s["start"] + s["len"]))
    first = s["start"] // 8 * 8 + 7 - s["start"] % 8        # position counted from the top bit of byte 0
    return {p // 8 * 8 + 7 - p % 8 for p in range(first, first + s["len"])}


def may_coexist(a: dict, b: dict, signals: dict) -> bool:
    """False if some multiplexor, also a nested one, can never select both."""
    def conditions(s):
        out = {}
        while s and s["mux_ranges"] and s["mux_by"] not in out:
            out[s["mux_by"]] = s["mux_ranges"]
            s = signals.get(s["mux_by"])
        return out
    x, y = conditions(a), conditions(b)
    return all(any(p <= v and u <= q for p, q in x[k] for u, v in y[k]) for k in x.keys() & y.keys())


def raw_value(s: dict, data: bytes):
    """Raw number, or None if the frame is too short."""
    size = len(data) * 8
    if s["intel"]:
        shift = s["start"]
        if shift + s["len"] > size:
            return None
        whole = int.from_bytes(data, "little")
    else:
        # DBC @0: start is the MSB; the signal runs down to bit 0, then on at bit 7 of the next byte
        shift = size - (s["start"] // 8 * 8 + 7 - s["start"] % 8) - s["len"]
        if shift < 0:
            return None
        whole = int.from_bytes(data, "big")
    raw = whole >> shift & (1 << s["len"]) - 1
    if s["float"]:
        return struct.unpack({16: ">e", 32: ">f", 64: ">d"}[s["len"]], raw.to_bytes(s["len"] // 8, "big"))[0]
    if s["signed"] and raw >> s["len"] - 1:
        raw -= 1 << s["len"]
    return raw


def j1939_state(s: dict, raw) -> str | None:
    """J1939-71: all ones is 'not available', the code below it 'error'; from 8 bits on the top byte decides."""
    if s["float"] or s["signed"] or s["len"] < 2:
        return None
    top, ones = (raw >> s["len"] - 8, 0xFF) if s["len"] >= 8 else (raw, (1 << s["len"]) - 1)
    return "not available" if top == ones else "error" if top == ones - 1 else None


def pgn(can_id: int) -> int:
    p = can_id >> 8 & 0x3FFFF
    return p if (p >> 8 & 0xFF) >= 240 else p & 0x3FF00       # PDU1: the low byte is the destination


def decode(msg: dict, data: bytes, j1939: bool) -> tuple[dict, list[str]]:
    """({signal: (value, state)}, signals cut off by a short frame)"""
    raws = {n: raw_value(s, data) for n, s in msg["signals"].items()}

    def active(s, depth=0):
        if not s["mux_ranges"]:
            return True
        sel = msg["signals"][s["mux_by"]]
        got = raws[sel["name"]]
        return got is not None and depth < 8 and active(sel, depth + 1) and any(a <= got <= b for a, b in s["mux_ranges"])
    out, cut = {}, []
    for n, s in msg["signals"].items():
        if not active(s):
            continue
        if raws[n] is None:
            cut.append(n)
            continue
        state = j1939_state(s, raws[n]) if j1939 else None
        out[n] = (raws[n] * s["factor"] + s["offset"], state or (s["labels"].get(raws[n]) if not s["float"] else None), state is not None)
    return out, cut


def read_log(lines):
    """Yield (line number, time or None, bus, id with bit 31 for extended, data) or (line number, None)."""
    for n, line in enumerate(lines, 1):
        if not line.strip():
            continue
        if m := LOG_L.match(line):
            t, bus, cid, data = float(m[1]), m[2], m[3], m[5].replace(".", "")
        elif (m := LOG_C.match(line)) and "remote request" not in line:
            t, bus, cid, data = float(m[1]) if m[1] else None, m[2], m[3], "".join(m[4].split())
        else:
            yield n, None
            continue
        # candump prints extended ids with 8 digits even when they are small
        yield n, (t, bus, int(cid, 16) | (EXT if len(cid) == 8 else 0), bytes.fromhex(data))


def fmt(v: float) -> str:
    return f"{round(v, 6):.10g}"


def show_id(i: int) -> str:
    return f"{i & 0x1FFFFFFF:08X}" if i & EXT else f"{i:03X}"


def self_test() -> int:
    # cantools README: this DBC message and frame print "Enable: Enabled, AverageRadius: 0.0 m, Temperature: 255.92 degK".
    # By hand: 0x80 4A 0F, start 0 = lowest bit of byte 0: 0 | 01001010 | 000 = 0x250 = 592; 592 * 0.01 + 250 = 255.92
    d = Dbc(b'''BO_ 496 ExampleMessage: 8 PCM1
 SG_ Temperature : 0|12@0- (0.01,250) [229.53|270.47] "degK"  PCM1,FOO
 SG_ AverageRadius : 6|6@0+ (0.1,0) [0|5] "m" Vector__XXX
 SG_ Enable : 7|1@0+ (1,0) [0|0] "-" Vector__XXX
VAL_ 496 Enable 1 "Enabled" 0 "Disabled" ;
''')
    got, cut = decode(d.messages[496], bytes.fromhex("804A0F0000000000"), False)
    assert round(got["Temperature"][0], 6) == 255.92 and got["AverageRadius"][0] == 0 and got["Enable"][:2] == (1, "Enabled"), got
    assert d.findings == [] and cut == []

    def one(sig, data, extra=b"", j=False, mid=1):
        x = Dbc(b"BO_ %d M: 8 X\n SG_ S : %s\n%s" % (mid, sig, extra))
        return decode(x.messages[mid], bytes.fromhex(data), j)[0].get("S")
    # 0x1234 in bytes 0-1: Motorola reads 0x1234 = 4660, Intel 0x3412 = 13330
    assert one(b'7|16@0+ (1,0) [0|0] ""', "1234")[0] == 4660
    assert one(b'0|16@1+ (1,0) [0|0] ""', "1234")[0] == 13330
    # signed 4 bits: 0b1110 = -2; float32 1.5 = 0x3FC00000, little-endian on the wire
    assert one(b'4|4@1- (1,0) [0|0] ""', "E0")[0] == -2
    assert one(b'0|32@1- (1,0) [0|0] ""', "0000C03F", b"SIG_VALTYPE_ 1 S : 1;\n")[0] == 1.5
    # J1939-71 SPN 190 engine speed: 0.125 rpm/bit, bytes 4-5, so raw 0x2580 = 9600 is 1200 rpm; 0xFFFF is not available
    rpm = b'24|16@1+ (0.125,0) [0|8031.875] "rpm"'
    assert one(rpm, "FFFFFF8025FFFFFF", j=True) == (1200, None, False)
    assert one(rpm, "FFFFFFFFFFFFFFFF", j=True)[1] == "not available" and one(rpm, "FFFFFF00FEFFFFFF", j=True)[1] == "error"
    # PGN 61444 = 0xF004 from any source; PDU1 0xEA00 (request) drops the destination
    assert pgn(0x0CF00400) == pgn(0x18F00427) == 61444 and pgn(0x18EAFF00) == 0xEA00
    # multiplexing, plain and with ranges
    mux = Dbc(b'''BO_ 5 X: 3 E
 SG_ Page M : 0|8@1+ (1,0) [0|0] "" E
 SG_ A m0 : 8|8@1+ (1,0) [0|0] "" E
 SG_ B m1 : 8|16@1+ (1,0) [0|0] "" E
SG_MUL_VAL_ 5 B Page 1-1, 4-6;
''')
    assert mux.findings == []
    assert set(decode(mux.messages[5], b"\x00\x07\x00", False)[0]) == {"Page", "A"}
    assert set(decode(mux.messages[5], b"\x05\x07\x00", False)[0]) == {"Page", "B"}
    assert decode(mux.messages[5], b"\x01\x07", False)[1] == ["B"]       # short frame
    # lint: a Motorola start bit given as the LSB (8 instead of 7) runs out of a 2-byte message
    assert [f["rule"] for f in Dbc(b"BO_ 217056256 EEC1: 8 X\n").findings] == ["no-extended-flag"]
    bad = Dbc(b'CM_ "text\n SG_ not a signal";\nBO_ 7 X: 2 E\n SG_ S : 8|16@0+ (1,0) [0|0] "" E\n SG_ T : 0|8@1+ (1,0) [0|300] "" E\n SG_ U : 4|8@1+ (1,0) [0|0] "" E\n SG_ broken\n')
    assert [(f["rule"], f["line"]) for f in bad.findings] == [("outside-message", 4), ("range", 5), ("overlap", 6), ("bad-signal", 7)], bad.findings
    assert Dbc("BO_ 1 M: 8 X\n SG_ S : 0|8@1+ (1,-40) [0|0] \"°C\" X\n".encode("cp1252")).messages[1]["signals"]["S"]["unit"] == "°C"
    log = ["(1.5) can0 044#2A36", "(1.5) can0 00000044#2A", " can0  1F0   [2]  80 4A", "(1.5) can0 123#R", "(1.5) can0 123##1AABB", "junk"]
    assert [x[1] and x[1][2:] for x in read_log(log)] == [(0x44, b"\x2a\x36"), (EXT | 0x44, b"\x2a"), (0x1F0, b"\x80\x4a"), None, (0x123, b"\xaa\xbb"), None]
    print("self-test ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("dbc", nargs="?")
    ap.add_argument("log", nargs="?", metavar="CANDUMP_LOG", help="candump -L file or console output; without it only the DBC is checked")
    ap.add_argument("--j1939", action="store_true", help="match by PGN and treat FF/FE codes as not available/error")
    ap.add_argument("--message", action="append", default=[], help="only this message (repeatable)")
    ap.add_argument("--csv", action="store_true", help="one row per decoded signal and frame")
    ap.add_argument("--json", action="store_true", help="the summary as JSON")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if not a.dbc:
        ap.error("give a DBC file")
    path = a.dbc
    try:
        with open(path, "rb") as fh:
            dbc = Dbc(fh.read())
        if not dbc.messages:
            print(f"error: {path}: no BO_ message found, not a DBC file", file=sys.stderr)
            return 2
        lines = []
        if a.log:
            path = a.log
            with open(path, encoding="utf-8", errors="replace") as fh:
                lines = fh.readlines()
    except OSError as exc:
        print(f"error: {path}: {exc.strerror}", file=sys.stderr)
        return 2
    j1939 = a.j1939 or dbc.j1939
    by_pgn = {pgn(i): m for i, m in dbc.messages.items() if i & EXT} if j1939 else {}
    stats: dict[tuple, dict] = {}
    unknown: dict[str, int] = {}
    skipped: list[int] = []
    frames = 0
    out = csv.writer(sys.stdout, lineterminator="\n")
    if a.csv:
        out.writerow(["time", "bus", "id", "message", "signal", "value", "unit", "label"])
    for n, rec in read_log(lines):
        if rec is None:
            skipped.append(n)
            continue
        t, bus, cid, data = rec
        frames += 1
        msg = dbc.messages.get(cid) or (by_pgn.get(pgn(cid)) if cid & EXT else None)
        if msg is None:
            unknown[show_id(cid)] = unknown.get(show_id(cid), 0) + 1
            continue
        if a.message and msg["name"] not in a.message:
            continue
        st = stats.setdefault((bus, cid), {"bus": bus, "id": show_id(cid), "message": msg["name"], "frames": 0, "first": t, "last": t, "short": 0, "signals": {}})
        st["frames"] += 1
        st["last"] = t
        got, cut = decode(msg, data, j1939)
        st["short"] += bool(cut)
        for name, (v, label, invalid) in got.items():
            s = msg["signals"][name]
            r = st["signals"].setdefault(name, {"n": 0, "min": None, "max": None, "last": None, "unit": s["unit"], "label": None, "invalid": 0, "out_of_range": 0})
            if a.csv:
                out.writerow([t, bus, show_id(cid), msg["name"], name, "" if invalid else fmt(v), s["unit"], label or ""])
            if invalid:
                r["invalid"] += 1
                continue
            r["n"] += 1
            r["min"] = v if r["min"] is None else min(v, r["min"])
            r["max"] = v if r["max"] is None else max(v, r["max"])
            r["last"], r["label"] = v, label
            eps = abs(s["factor"]) / 2
            r["out_of_range"] += s["max"] > s["min"] and not s["min"] - eps <= v <= s["max"] + eps
    errors = sum(f["severity"] == "error" for f in dbc.findings)
    if a.csv:
        return 1 if errors else 0
    if a.json:
        print(json.dumps({"messages": list(stats.values()), "unknown": unknown, "skipped_lines": skipped, "findings": dbc.findings}, indent=2))
        return 1 if errors else 0
    for st in stats.values():
        gap = f", every {(st['last'] - st['first']) / (st['frames'] - 1) * 1000:.0f} ms" if st["frames"] > 1 and st["first"] is not None else ""
        short = f", {st['short']} too short for all signals" if st["short"] else ""
        print(f"{st['bus']} {st['id']} {st['message']}: {st['frames']} frames{gap}{short}")
        for name, r in st["signals"].items():
            if not r["n"]:
                print(f"    {name}: never valid ({r['invalid']} not available or error)")
                continue
            span = fmt(r["min"]) if r["min"] == r["max"] else f"{fmt(r['min'])} .. {fmt(r['max'])}"
            extra = (f" = {r['label']}" if r["label"] else "") + (f", {r['invalid']} not available or error" if r["invalid"] else "")
            extra += f", {r['out_of_range']} outside the declared range" if r["out_of_range"] else ""
            print(f"    {name}: {span}{' ' + r['unit'] if r['unit'] else ''} (last {fmt(r['last'])}{extra})")
    if unknown:
        print("not in the DBC: " + ", ".join(f"{k} x{v}" for k, v in sorted(unknown.items(), key=lambda x: -x[1])[:10]))
    if skipped:
        print(f"not read: {len(skipped)} lines (first: line {skipped[0]})")
    for f in dbc.findings:
        print(f"{a.dbc}:{f['line']} [{f['severity']}] {f['rule']}: {f['message']}")
    print(f"{len(dbc.messages)} messages in the DBC, {frames} frames read, {errors} errors, {len(dbc.findings) - errors} warnings")
    return 1 if errors else 0


if __name__ == "__main__":
    if hasattr(signal, "SIGPIPE"):
        signal.signal(signal.SIGPIPE, signal.SIG_DFL)     # "| head" on a long --csv
    raise SystemExit(main())
