#!/usr/bin/env python3
"""Fit a local fallback font to a web font: size-adjust and the metric overrides.

Usage: font_fallback.py [--text FILE] [--family NAME] [--local NAME]... [--json] WEBFONT FALLBACK

Fonts: .ttf, .otf, .woff, .ttc (first font, or FILE.ttc#2). Not .woff2.
Exit: 0 done, 1 done but with a warning about the web font, 2 unreadable input.
"""
from __future__ import annotations

import argparse
import json
import re
import struct
import sys
import zlib
from collections import Counter
from pathlib import Path

SAMPLE = """The train was late again, so we bought two coffees and waited near the old clock. A man with a green
umbrella asked which platform he needed. Nobody knew, but everyone had an opinion. After twenty minutes the board
changed, the crowd moved to the other side, and our seats were gone. We stood by the window and counted bridges,
farms and small gardens until the city began. It was a quiet day in March, and just the right kind of journey."""


class Bad(ValueError):
    pass


class Font:
    def __init__(self, data: bytes, index: int = 0):
        self.data, base = data, 0
        if data[:4] == b"wOF2":
            raise Bad("WOFF2 needs a Brotli decoder; convert it first: fonttools ttLib.woff2 decompress FILE")
        if data[:4] == b"ttcf":
            count, = struct.unpack_from(">L", data, 8)
            if index >= count:
                raise Bad(f"the collection has only {count} fonts")
            base, = struct.unpack_from(">L", data, 12 + 4 * index)
        self.tables = {}
        if data[:4] == b"wOFF":
            for i in range(struct.unpack_from(">H", data, 12)[0]):
                tag, off, size, full, _ = struct.unpack_from(">4sLLLL", data, 44 + 20 * i)
                self.tables[tag] = (off, size, full)
        elif data[base:base + 4] in (b"\0\1\0\0", b"OTTO", b"true"):
            for i in range(struct.unpack_from(">H", data, base + 4)[0]):
                tag, _, off, size = struct.unpack_from(">4sLLL", data, base + 12 + 16 * i)
                self.tables[tag] = (off, size, size)
        else:
            raise Bad("not a TrueType, OpenType or WOFF font")
        self.upem, = struct.unpack_from(">H", self.table("head"), 18)
        hhea = self.table("hhea")
        if not self.upem:
            raise Bad("unitsPerEm is 0")
        self.hhea = struct.unpack_from(">hhh", hhea, 4)
        os2 = self.table("OS/2", optional=True)
        self.typo = self.win = None
        self.xavg, self.use_typo, self.weight = None, False, None
        if len(os2) >= 78:
            self.xavg, self.weight = struct.unpack_from(">hH", os2, 2)
            self.use_typo = bool(struct.unpack_from(">H", os2, 62)[0] & 128)
            self.typo = struct.unpack_from(">hhh", os2, 68)
            self.win = struct.unpack_from(">HH", os2, 74)
        count, = struct.unpack_from(">H", hhea, 34)
        hmtx = self.table("hmtx")
        self.widths = [struct.unpack_from(">H", hmtx, 4 * i)[0] for i in range(count)]
        if not self.widths:
            raise Bad("hmtx has no widths")
        self.cmap = self._cmap(self.table("cmap"))
        self.names = self._names(self.table("name", optional=True))
        self.axes = self._axes(self.table("fvar", optional=True))

    def table(self, tag: str, optional: bool = False) -> bytes:
        if tag.encode() not in self.tables:
            if optional:
                return b""
            raise Bad(f"table {tag} is missing")
        off, size, full = self.tables[tag.encode()]
        raw = self.data[off:off + size]
        return zlib.decompress(raw) if size < full else raw

    @staticmethod
    def _cmap(t: bytes) -> dict[int, int]:
        subs = {struct.unpack_from(">HHL", t, 4 + 8 * i)[:2]: struct.unpack_from(">HHL", t, 4 + 8 * i)[2]
                for i in range(struct.unpack_from(">H", t, 2)[0])}
        for key in ((3, 10), (0, 6), (0, 4), (3, 1), (0, 3), (0, 2), (0, 1), (0, 0)):
            if key not in subs:
                continue
            o, out = subs[key], {}
            fmt, = struct.unpack_from(">H", t, o)
            if fmt == 12:
                for i in range(struct.unpack_from(">L", t, o + 12)[0]):
                    a, b, g = struct.unpack_from(">LLL", t, o + 16 + 12 * i)
                    out.update((c, g + c - a) for c in range(a, min(b, 0x10FFFF) + 1))
                return out
            if fmt == 4:
                n = struct.unpack_from(">H", t, o + 6)[0] // 2
                col = lambda k, f: struct.unpack_from(f">{n}{f}", t, o + 14 + 2 * n * k + (2 if k else 0))
                for i, (end, start, delta, ro) in enumerate(zip(col(0, "H"), col(1, "H"), col(2, "h"), col(3, "H"))):
                    for c in range(start, min(end, 0xFFFE) + 1):
                        g = c
                        if ro:
                            at = o + 16 + 6 * n + 2 * i + ro + 2 * (c - start)
                            g = struct.unpack_from(">H", t, at)[0] if at + 2 <= len(t) else 0
                            if not g:
                                continue
                        if (g + delta) & 0xFFFF:
                            out[c] = (g + delta) & 0xFFFF
                return out
        raise Bad("no Unicode cmap (a symbol font?)")

    @staticmethod
    def _names(t: bytes) -> dict[int, str]:
        out = {}
        if len(t) < 6:
            return out
        n, base = struct.unpack_from(">HH", t, 2)
        for i in range(n):
            plat, _, lang, nid, size, off = struct.unpack_from(">6H", t, 6 + 12 * i)
            if plat == 3 and (nid not in out or lang == 0x409):
                out[nid] = t[base + off:base + off + size].decode("utf-16-be", "replace")
        return out

    @staticmethod
    def _axes(t: bytes) -> dict[str, tuple[float, ...]]:
        if not t:
            return {}
        off, _, n, size = struct.unpack_from(">4H", t, 4)
        recs = [struct.unpack_from(">4slll", t, off + size * i) for i in range(n)]
        return {r[0].decode("latin-1"): tuple(x / 65536 for x in r[1:]) for r in recs}

    def width(self, ch: str) -> float | None:
        """Advance width in em, None if the font has no glyph for the character."""
        g = self.cmap.get(ord(ch))
        return None if g is None else self.widths[min(g, len(self.widths) - 1)] / self.upem

    def vertical(self) -> dict[str, tuple[float, float, float]]:
        """(ascent, descent, line gap) in em, descent positive, as browsers take them per system."""
        a, d, gap = self.hhea
        mac = (a, -d, gap)
        if self.use_typo:
            mac = win = (self.typo[0], -self.typo[1], self.typo[2])
        elif self.win and any(self.win):
            win = (*self.win, max(0, gap - (sum(self.win) - (a - d))))
        else:
            win = mac
        if not any(mac[:2]):                # hhea is empty in some old fonts
            mac = win
        return {"macOS, Linux, Android": tuple(x / self.upem for x in mac), "Windows": tuple(x / self.upem for x in win)}


def fit(web: Font, back: Font, text: str) -> dict:
    chars = Counter(re.sub(r"\s+", " ", text.strip()))
    both = {c: n for c, n in chars.items() if web.width(c) is not None and back.width(c) is not None}
    w = sum(n * web.width(c) for c, n in both.items())
    b = sum(n * back.width(c) for c, n in both.items())
    if not w or not b:
        raise Bad("the text has no character that is in both fonts")
    adj = round(w / b, 4)
    asc, desc, gap = web.vertical()["macOS, Linux, Android"]
    words = []
    for word in set(text.split()):
        if len(word) > 3 and all(c in both for c in word):
            words.append((sum(back.width(c) for c in word) * adj / sum(web.width(c) for c in word) - 1, word))
    return {"size_adjust": adj, "ascent": asc, "descent": desc, "line_gap": gap,
            "ascent_override": asc / adj, "descent_override": desc / adj, "line_gap_override": gap / adj,
            "missing_web": sorted(c for c in chars if web.width(c) is None),
            "missing_fallback": sorted(c for c in chars if back.width(c) is None),
            "word_error": [min(words), max(words)] if words else None}


def pct(x: float) -> str:
    return f"{x * 100:.2f}".rstrip("0").rstrip(".") + "%"


def quote(s: str) -> str:
    return '"' + re.sub(r'["\\\x00-\x1f]', "", s) + '"'


def load(arg: str) -> Font:
    m = re.fullmatch(r"(.+\.[to]tc)#(\d+)", arg, re.I)
    return Font(Path(m[1] if m else arg).read_bytes(), int(m[2]) - 1 if m and int(m[2]) else 0)


def warnings(web: Font, back: Font, r: dict) -> list[str]:
    out = []
    mac, win = web.vertical().values()
    if any(abs(x - y) > 0.005 for x, y in zip(mac, win)):
        out.append(f"the web font has another line box on Windows ({sum(win):.3f} em) than elsewhere ({sum(mac):.3f} em): "
                   "put the web font overrides below into its own @font-face too")
    if web.axes:
        out.append("variable font: widths are for the default (" + ", ".join(f"{k} {v[1]:g}" for k, v in web.axes.items())
                   + "); make a static instance for each other weight you use")
    if back.axes:
        out.append("the fallback is a variable font, measured at its default")
    if web.weight and back.weight and abs(web.weight - back.weight) >= 200:
        out.append(f"weights differ: web font {web.weight}, fallback {back.weight}")
    if r["missing_web"]:
        out.append("not in the web font, the browser takes them from the fallback: " + " ".join(r["missing_web"][:20]))
    if r["missing_fallback"]:
        out.append("not in the fallback, left out of the width: " + " ".join(r["missing_fallback"][:20]))
    return out


def self_test() -> None:
    def font(upem, widths, hhea, typo, win, sel=0, woff=False) -> bytes:
        """widths: {char: advance}; glyph 1.. in order of the characters"""
        cs = sorted(widths)
        n = len(cs) + 1
        seg = [(ord(c), ord(c), i + 1 - ord(c)) for i, c in enumerate(cs)] + [(0xFFFF, 0xFFFF, 1)]
        k = len(seg)
        sub = struct.pack(">HHHHHHH", 4, 16 + 8 * k, 0, 2 * k, 0, 0, 0) + b"".join(struct.pack(">H", s[1]) for s in seg) + b"\0\0"
        sub += b"".join(struct.pack(">H", s[0]) for s in seg) + b"".join(struct.pack(">H", s[2] & 0xFFFF) for s in seg) + bytes(2 * k)
        t = {b"head": bytes(18) + struct.pack(">H", upem) + bytes(34),
             b"hhea": bytes(4) + struct.pack(">hhh", *hhea) + bytes(24) + struct.pack(">H", n),
             b"hmtx": struct.pack(">HH", 500, 0) + b"".join(struct.pack(">HH", widths[c], 0) for c in cs),
             b"cmap": struct.pack(">HHHHL", 0, 1, 3, 1, 12) + sub,
             b"OS/2": struct.pack(">HhH", 4, 999, 400) + bytes(56) + struct.pack(">HHHhhhHH", sel, 0, 0, *typo, *win)}
        pos, head, body = (44 + 20 * len(t) if woff else 12 + 16 * len(t)), b"", b""
        for tag, d in t.items():
            z = min(zlib.compress(d), d, key=len) if woff else d
            head += struct.pack(">4sLLLL", tag, pos + len(body), len(z), len(d), 0) if woff else struct.pack(">4sLLL", tag, 0, pos + len(body), len(d))
            body += z
        return (b"wOFF" + bytes(8) + struct.pack(">H", len(t)) + bytes(30) if woff else b"\0\1\0\0" + struct.pack(">H", len(t)) + bytes(6)) + head + body

    # by hand, text "aab": web (600+600+300)/1000 = 1.5 em, fallback (1000+1000+400)/2000 = 1.2 em -> 1.5/1.2 = 125 %
    # ascent 950/1000 = 95 % of the web font size -> 95/1.25 = 76 %; descent 250 -> 25/1.25 = 20 %; gap 50 -> 5/1.25 = 4 %
    args = dict(upem=1000, widths={"a": 600, "b": 300, " ": 250}, hhea=(950, -250, 50), typo=(700, -200, 100), win=(1100, 300))
    back = Font(font(2000, {"a": 1000, "b": 400, " ": 500}, (1800, -400, 0), (0, 0, 0), (0, 0)))
    for woff in (False, True):
        web = Font(font(**args, woff=woff))
        r = fit(web, back, "aab")
        assert [round(r[k], 6) for k in ("size_adjust", "ascent_override", "descent_override", "line_gap_override")] == [1.25, .76, .2, .04], r
    # Windows without USE_TYPO_METRICS: usWin 1.1 + 0.3; gap 50 - (1400 - 1200) < 0 -> 0
    assert web.vertical()["Windows"] == (1.1, .3, 0)
    # edge: with USE_TYPO_METRICS (bit 7) every system takes sTypo
    typo = Font(font(**args, sel=128)).vertical()
    assert set(typo.values()) == {(.7, .2, .1)}, typo
    # edge: a character that one font lacks does not count: "c" is ignored, result stays 125 %
    r = fit(web, back, "aabc")
    assert (r["size_adjust"], r["missing_web"]) == (1.25, ["c"])
    # malformed
    good = font(**args)
    for junk in (b"", b"wOF2" + bytes(40), good[:200], b"\0\1\0\0" + bytes(8), b"<html>not found</html>"):
        try:
            Font(junk)
        except (Bad, struct.error):
            continue
        raise AssertionError(junk[:10])
    print("self-test ok")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("webfont", nargs="?")
    ap.add_argument("fallback", nargs="?")
    ap.add_argument("--text", metavar="FILE", help="UTF-8 text from the real page; default is an English sample")
    ap.add_argument("--family", help="CSS family name of the web font; default is the name in the file")
    ap.add_argument("--local", action="append", metavar="NAME", help="name for local(); default is the name in the fallback file")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        self_test()
        return 0
    if not a.webfont:
        ap.error("a web font and a fallback font are needed")
    fonts, text = [], SAMPLE
    for path in filter(None, (a.webfont, a.fallback)):
        try:
            fonts.append(load(path))
        except OSError as e:
            print(f"error: {path}: {e.strerror}", file=sys.stderr)
            return 2
        except (Bad, struct.error, zlib.error) as e:
            print(f"error: {path}: {e if isinstance(e, Bad) else 'damaged font file'}", file=sys.stderr)
            return 2
    if len(fonts) < 2:
        ap.error("a fallback font is needed")
    if a.text:
        try:
            text = Path(a.text).read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError) as e:
            print(f"error: {a.text}: {getattr(e, 'strerror', None) or 'not UTF-8'}", file=sys.stderr)
            return 2
    web, back = fonts
    try:
        r = fit(web, back, text)
    except Bad as e:
        print(f"error: {a.text or a.fallback}: {e}", file=sys.stderr)
        return 2
    family = a.family or web.names.get(16) or web.names.get(1) or "Web Font"
    local = a.local or list(dict.fromkeys(back.names[i] for i in (4, 6) if back.names.get(i))) or ["Arial"]
    notes = warnings(web, back, r)
    if a.json:
        print(json.dumps({"family": family, "local": local, **r, "vertical": web.vertical(), "warnings": notes}, indent=2))
        return 1 if notes else 0
    print(f"/* {family} -> {local[0]} */")
    print(f"@font-face {{\n  font-family: {quote(family + ' Fallback')};\n  src: {', '.join(f'local({quote(n)})' for n in local)};")
    print(f"  size-adjust: {pct(r['size_adjust'])};")
    for k in ("ascent", "descent", "line_gap"):
        print(f"  {k.replace('_', '-')}-override: {pct(r[k + '_override'])};")
    print(f"}}\n/* use: font-family: {quote(family)}, {quote(family + ' Fallback')}, sans-serif; */")
    print("/* web font overrides: " + " ".join(f"{k.replace('_', '-')}-override: {pct(r[k])};" for k in ("ascent", "descent", "line_gap")) + " */\n")
    for system, v in web.vertical().items():
        print(f"web font on {system}: ascent {v[0]:.3f}, descent {v[1]:.3f}, gap {v[2]:.3f}, line-height normal {sum(v):.3f}")
    if r["word_error"]:
        (lo, lw), (hi, hw) = r["word_error"]
        print(f"after size-adjust, words are {lo * 100:+.1f}% ({lw}) to {hi * 100:+.1f}% ({hw}) off; the whole text fits exactly")
    if web.xavg and back.xavg:
        naive = web.xavg / web.upem / (back.xavg / back.upem)
        print(f"xAvgCharWidth alone would give size-adjust {pct(naive)}")
    for n in notes:
        print(f"warning: {n}")
    return 1 if notes else 0


if __name__ == "__main__":
    raise SystemExit(main())
