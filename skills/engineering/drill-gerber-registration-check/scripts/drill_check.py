#!/usr/bin/env python3
"""Check Excellon drill files against the copper Gerbers of the outer layers.

Usage: drill_check.py [--min-ring MM] [--limit N] [--json] FILE...
       FILE = drill files and the top and bottom copper Gerber, in any order

Exit: 0 no error finding, 1 error finding(s), 2 unreadable input.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

INCH = 25.4
WORD = re.compile(r"([XYIJ])([+-]?[\d.]+)")
CELL = 1.0
TOL = 0.05          # mm, hole centre to pad centre when a reading of the coordinates is tested


# ---------------------------------------------------------------- Gerber

class Shape:
    """Aperture: inside(x, y) around its centre, half extents, and an exact ring where one is easy."""

    def __init__(self, kind, w, h, prims=None):
        self.kind, self.w, self.h, self.prims = kind, w, h, prims or []

    def ring(self, dx, dy, r):
        """Copper left around a hole of radius r at (dx, dy) from the pad centre; negative = breakout."""
        dx, dy, a, b = abs(dx), abs(dy), self.w / 2, self.h / 2
        if self.kind == "C":
            return a - math.hypot(dx, dy) - r
        if self.kind == "R":
            return min(a - dx, b - dy) - r
        if self.kind == "O":
            c = min(a, b)
            return c - math.hypot(max(0, dx - (a - c)), max(0, dy - (b - c))) - r
        return None


def in_poly(x, y, pts):
    hit = False
    for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            hit = not hit
    return hit


def ring_by_probe(shape, dx, dy, r, limit=5.0):
    """Ring of a macro pad: the largest circle around the hole centre that stays in the copper, minus r."""
    def full(rad):
        return all(any_prim(shape.prims, dx + rad * math.cos(k * math.pi / 36), dy + rad * math.sin(k * math.pi / 36)) for k in range(72))
    if not any_prim(shape.prims, dx, dy):
        return -r
    lo, hi = 0.0, limit
    for _ in range(14):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if full(mid) else (lo, mid)
    return lo - r


def any_prim(prims, x, y):
    hit = False
    for exposure, kind, data in prims:      # later primitives with exposure 0 cut earlier ones
        if (math.hypot(x - data[0], y - data[1]) <= data[2]) if kind == "circle" else in_poly(x, y, data):
            hit = exposure
    return hit


def calc(expr: str, var: dict) -> float:
    """Arithmetic of aperture macros: + - x / ( ) and $n."""
    toks = re.findall(r"\$\d+|\d+\.?\d*|\.\d+|[-+xX/()]", expr)
    if "".join(toks) != re.sub(r"\s", "", expr):
        raise ValueError(f"macro expression {expr!r}")
    pos = 0

    def atom():
        nonlocal pos
        t = toks[pos] if pos < len(toks) else ""
        pos += 1
        if t == "(":
            v = total()
            pos += 1
            return v
        if t in "+-" and t:
            return -atom() if t == "-" else atom()
        if t[:1] == "$":
            return var.get(int(t[1:]), 0.0)
        return float(t)

    def product():
        nonlocal pos
        v = atom()
        while pos < len(toks) and toks[pos] in "xX/":
            op = toks[pos]
            pos += 1
            w = atom()
            v = v / w if op == "/" else v * w
        return v

    def total():
        nonlocal pos
        v = product()
        while pos < len(toks) and toks[pos] in "+-":
            op = toks[pos]
            pos += 1
            w = product()
            v = v + w if op == "+" else v - w
        return v
    return total()


def macro_shape(body, params, scale):
    var = {i + 1: p for i, p in enumerate(params)}
    prims = []
    for stmt in body:
        if m := re.match(r"\$(\d+)=(.+)", stmt):
            var[int(m[1])] = calc(m[2], var)
            continue
        if stmt.lstrip().startswith("0"):       # comment
            continue
        code, *v = [calc(x, var) for x in stmt.split(",")]
        s = scale

        def rot(pts, deg):
            c, n = math.cos(math.radians(deg)), math.sin(math.radians(deg))
            return [((x * c - y * n) * s, (x * n + y * c) * s) for x, y in pts]
        if code == 1:
            (x, y), = rot([(v[2], v[3])], v[4] if len(v) > 4 else 0)
            prims.append((v[0] != 0, "circle", (x, y, v[1] / 2 * s)))
        elif code == 4:
            n = int(v[1])
            prims.append((v[0] != 0, "poly", rot(list(zip(v[2:2 + 2 * n:2], v[3:3 + 2 * n:2])), v[4 + 2 * n] if len(v) > 4 + 2 * n else 0)))
        elif code == 5:
            n = int(v[1])
            prims.append((v[0] != 0, "poly", rot([(v[2] + v[4] / 2 * math.cos(2 * math.pi * k / n), v[3] + v[4] / 2 * math.sin(2 * math.pi * k / n)) for k in range(n)], v[5] if len(v) > 5 else 0)))
        elif code in (2, 20):
            w, x1, y1, x2, y2 = v[1:6]
            d = math.hypot(x2 - x1, y2 - y1) or 1
            ox, oy = -(y2 - y1) / d * w / 2, (x2 - x1) / d * w / 2
            prims.append((v[0] != 0, "poly", rot([(x1 + ox, y1 + oy), (x2 + ox, y2 + oy), (x2 - ox, y2 - oy), (x1 - ox, y1 - oy)], v[6] if len(v) > 6 else 0)))
        elif code in (21, 22):
            w, h, x, y = v[1:5]
            x, y = (x - w / 2, y - h / 2) if code == 21 else (x, y)
            prims.append((v[0] != 0, "poly", rot([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], v[5] if len(v) > 5 else 0)))
        else:
            raise ValueError(f"macro primitive {code:g}")
    ext = [abs(c) for _, k, d in prims for c in ((abs(d[0]) + d[2], abs(d[1]) + d[2]) if k == "circle" else [q for p in d for q in p])]
    e = 2 * max(ext, default=0)
    return Shape("M", e, e, prims)


class Gerber:
    def __init__(self, text: str, name: str):
        self.name = name
        self.pads: list[tuple] = []             # (x, y, Shape)
        self.lines: list[tuple] = []            # (x1, y1, x2, y2, width): pads and tracks drawn with strokes
        self.areas: list[list] = []
        self.notes: list[str] = []
        self.function = (re.search(r"TF\.FileFunction,([^*]*)", text) or ["", ""])[1]
        text = re.sub(r"(^|[*%])(?:\s*G0?4(?!\d)[^*]*\*)+", r"\1", text)      # comments may contain a % (EAGLE)
        self.scale, self.zero, self.ints, self.decs = None, "L", None, None
        self.ap: dict[int, Shape] = {}
        macros: dict[str, list] = {}
        x = y = 0.0
        op = cur = None
        dark, region, inc, outline = True, False, False, []
        for m in re.finditer(r"%([^%]*)%|([^*%]*)\*", text):
            if m[1] is not None:
                cmds = [c.strip() for c in re.sub(r"[\r\n]", "", m[1]).split("*") if c.strip()]
                if cmds and cmds[0].startswith("AM"):
                    macros[cmds[0][2:]] = cmds[1:]
                    continue
                for c in cmds:
                    if c.startswith("FS"):
                        f = re.match(r"FS([LTD]?)([AI]?).*?X(\d)(\d)", c)
                        if not f:
                            raise ValueError(f"cannot read the format {c}")
                        self.zero, inc, self.ints, self.decs = f[1] or "L", f[2] == "I", int(f[3]), int(f[4])
                    elif c.startswith("MO"):
                        self.scale = INCH if c[2:4] == "IN" else 1.0
                    elif c.startswith("LP"):
                        dark = c[2:3] != "C"
                    elif c.startswith("AD"):
                        self.aperture(c, macros)
                    elif c.startswith(("SR", "AB", "LM", "LR", "LS")) and c not in ("SR", "AB", "SRX1Y1I0J0", "LMN", "LR0", "LR0.0", "LS1", "LS1.0") and not re.match(r"SRX1Y1I0*\.?0*J0*\.?0*$", c):
                        self.note(f"{c[:2]} (step and repeat, block or transform) is not applied")
                continue
            c = re.sub(r"\s", "", m[2])
            for g in re.findall(r"G(\d+)", c):
                g = int(g)
                if g in (70, 71):
                    self.scale = INCH if g == 70 else 1.0
                elif g in (90, 91):
                    inc = g == 91
                elif g == 36:
                    region, outline = True, []
                elif g == 37:
                    region = False
                    self.close(outline, dark)
                    outline = []
            c = re.sub(r"G\d+", "", c)
            d = re.search(r"D(\d+)", c)
            if d:
                if int(d[1]) >= 10:
                    cur = int(d[1])
                    op = None if op == 3 else op
                    continue
                op = int(d[1])
            words = dict(WORD.findall(c))
            if not words and not d:
                continue
            if self.scale is None or self.decs is None:
                raise ValueError("no unit (%MO) or no coordinate format (%FS) before the first coordinate")
            nx = self.num(words["X"]) + (x if inc else 0) if "X" in words else x
            ny = self.num(words["Y"]) + (y if inc else 0) if "Y" in words else y
            if op == 3 and cur in self.ap and dark:
                self.pads.append((nx, ny, self.ap[cur]))
            elif op == 2 and region:
                self.close(outline, dark)
                outline = [(nx, ny)]
            elif op == 1 and region:
                outline.append((nx, ny))
            elif op == 1 and cur in self.ap and dark:
                self.lines.append((x, y, nx, ny, self.ap[cur].w))
            x, y = nx, ny

    def note(self, s):
        if s not in self.notes:
            self.notes.append(s)

    def close(self, pts, dark):
        if dark and len(pts) > 2:
            self.areas.append(pts)

    def num(self, s):
        return number(s, "T" if self.zero != "T" else "L", self.ints, self.decs) * self.scale

    def aperture(self, c, macros):
        m = re.match(r"ADD(\d+)([^,]+),?(.*)", c)
        if not m:
            return self.note(f"aperture not read: {c[:40]}")
        try:
            p = [float(v) for v in m[3].split("X") if v]
            k = self.scale or 1.0
            if m[2] == "C":
                s = Shape("C", p[0] * k, p[0] * k)
            elif m[2] in "RO":
                s = Shape(m[2], p[0] * k, p[1] * k)
            elif m[2] == "P":
                s = macro_shape([f"5,1,{int(p[1])},0,0,{p[0]},{p[2] if len(p) > 2 else 0}".replace(",-", ",0-")], [], k)
            elif m[2] in macros:
                s = macro_shape(macros[m[2]], p, k)
            else:
                return self.note(f"aperture D{m[1]} uses the unknown macro {m[2]}")
            self.ap[int(m[1])] = s
        except (ValueError, IndexError, ZeroDivisionError) as e:
            self.note(f"aperture D{m[1]} not read: {e}")


# ---------------------------------------------------------------- Excellon

def number(s: str, kept: str, ints: int, decs: int) -> float:
    """kept = which zeros are in the file: L leading (count from the left), T trailing (from the right)."""
    if "." in s:
        return float(s)
    sign, digits = (-1 if s[0] == "-" else 1), s.lstrip("+-")
    if kept == "L":
        digits = digits.ljust(ints + decs, "0")
        return sign * int(digits) / 10 ** (len(digits) - ints)
    return sign * int(digits) / 10 ** decs


class Drill:
    """Holes in mm. `reading` = (inch, kept zeros, integer digits, decimals) overrides the header."""

    def __init__(self, text: str, name: str, reading=None):
        self.name, self.holes, self.notes = name, [], []        # hole: (x, y, x2, y2, tool)
        self.tools: dict[int, list] = {}                        # number: [diameter mm or None, plated True/False/None]
        self.unread = 0
        self.unread_first = ""
        unit = zero = fmt = None
        plated = False if re.search(r"NON.?PLATED|NPTH", name, re.I) else True if re.search(r"(?<!N)PTH", name, re.I) else None
        lines = [l.strip() for l in text.splitlines()]
        body = " ".join(lines)
        if m := re.search(r"FILE_FORMAT\s*=\s*(\d):(\d)|FORMAT=\{(\d):(\d)", body):
            fmt = (int(m[1] or m[3]), int(m[2] or m[4]))
        if m := re.search(r"TF\.FileFunction,(\w+)", body):
            plated = {"Plated": True, "NonPlated": False}.get(m[1], plated)
        for l in lines:
            if m := re.match(r"(METRIC|INCH)\b(.*)", l):
                unit = m[1]
                zero = (re.search(r",\s*([LT])Z", m[2]) or [None, zero])[1]
                if f := re.search(r",\s*(0+)\.(0+)", m[2]):
                    fmt = (len(f[1]), len(f[2]))
            elif re.match(r"M7[12]\b", l):
                unit = "METRIC" if l[2] == "1" else "INCH"
                zero = (re.search(r",\s*([LT])Z", l) or [None, zero])[1]
        coords = [w for l in lines if re.match(r"[XYGR]", l) for _, w in WORD.findall(l)]
        self.decimal = bool(coords) and all("." in c for c in coords)
        self.declared = {"unit": unit, "zeros": zero, "format": fmt}
        if not reading:
            inch = unit != "METRIC"
            kept = zero or ("L" if any(re.match(r"[+-]?0\d", c) for c in coords) else "T")
            reading = (inch, kept, *(fmt or ((2, 4) if inch else (3, 3))))
        self.reading = reading
        k = INCH if reading[0] else 1.0
        num = lambda s: number(s, *reading[1:]) * k
        tool, x, y, inc = None, 0.0, 0.0, False
        route = down = False
        for l in lines:
            if m := re.match(r";\s*TYPE\s*=\s*(NON_)?PLATED", l):
                plated = not m[1]
            if m := re.match(r";.*Holesize\s+(\d+)\.\s*=\s*([\d.]+).*?\b(NON_)?PLAT\w*\s*(MI|MM)?", l):     # Allegro keeps the sizes only here
                self.tools.setdefault(int(m[1]), [None, None])[1] = not m[3]
                if m[4]:
                    self.tools[int(m[1])][0] = float(m[2]) * (0.0254 if m[4] == "MI" else 1.0)
            if not l or l[0] in ";(%" or re.match(r"(M(?!15|16|17|0[128]\b|25\b)\d+|FMAT|VER|ICI|INCH|METRIC|DETECT|ATC|FSB|SBK|BLKD|R,)", l):
                continue
            if m := re.match(r"T(\d+)(.*)", l):
                n = int(m[1])
                if d := re.search(r"C(\d*\.?\d+)", m[2]):
                    old = self.tools.get(n, [None, None])
                    self.tools[n] = [old[0] or float(d[1]) * k, plated if old[1] is None else old[1]]
                tool = n or None
                l = m[2] if WORD.search(m[2]) else ""
                if not l:
                    continue
            if m := re.match(r"R(\d+)(?=[XY])", l):
                w = dict(WORD.findall(l))
                for _ in range(int(m[1])):
                    x, y = x + (num(w["X"]) if "X" in w else 0), y + (num(w["Y"]) if "Y" in w else 0)
                    self.holes.append((x, y, x, y, tool))
                continue
            codes = [int(g) for g in re.findall(r"G(\d+)", l)]
            for g in codes:
                if g in (90, 91):
                    inc = g == 91
                elif g in (0, 5, 81):
                    route = g == 0
            if re.match(r"M1[567]", l):
                down = l.startswith("M15")
                continue
            first, _, second = l.partition("G85")
            w, w2 = dict(WORD.findall(first)), dict(WORD.findall(second))
            if set(codes) - {0, 1, 5, 81, 85, 90, 91, 40} or re.match(r"M", l) or not w and not codes:
                self.unread += l not in ("M00", "M01", "M08")
                self.unread_first = self.unread_first or l
                if not w:
                    continue
            if not w:
                continue
            nx = num(w["X"]) + (x if inc else 0) if "X" in w else x
            ny = num(w["Y"]) + (y if inc else 0) if "Y" in w else y
            if w2:
                ex, ey = num(w2["X"]) if "X" in w2 else nx, num(w2["Y"]) if "Y" in w2 else ny
                self.holes.append((nx, ny, ex, ey, tool))
                nx, ny = ex, ey
            elif route:
                if down:
                    self.holes.append((x, y, nx, ny, tool))
            else:
                self.holes.append((nx, ny, nx, ny, tool))
            x, y = nx, ny
        if tools := [n for n in self.tools if self.tools[n][1] is None]:
            for n in tools:
                self.tools[n][1] = plated


def reading_text(r) -> str:
    return f"{'inch' if r[0] else 'mm'} {r[2]}.{r[3]}, {'leading' if r[1] == 'L' else 'trailing'} zeros kept"


def readings(d: Drill):
    """All plausible readings, the one of the header first."""
    yield d.reading
    if d.decimal:
        yield (not d.reading[0], *d.reading[1:])
        return
    for inch in (d.reading[0], not d.reading[0]):
        for kept, i, n in [("T", 2, 4), ("T", 3, 3), ("T", 4, 2), ("T", 2, 3), ("T", 3, 5), ("T", 4, 4), ("L", 2, 4), ("L", 3, 3), ("L", 4, 2), ("L", 1, 5)]:
            if (inch, kept, i, n) != d.reading:
                yield (inch, kept, i, n)


# ---------------------------------------------------------------- checks

class Centres:
    def __init__(self, pads):
        self.pts = sorted({(round(x, 3), round(y, 3)) for x, y, _ in pads})
        self.grid = {}
        for x, y in self.pts:
            self.grid.setdefault((round(x / TOL), round(y / TOL)), []).append((x, y))

    def hit(self, x, y):
        i, j = round(x / TOL), round(y / TOL)
        return any(math.hypot(x - a, y - b) <= TOL for di in (-1, 0, 1) for dj in (-1, 0, 1) for a, b in self.grid.get((i + di, j + dj), ()))

    def fit(self, holes, dx=0.0, dy=0.0):
        return sum(self.hit(h[0] + dx, h[1] + dy) or h[:2] != h[2:4] and self.hit((h[0] + h[2]) / 2 + dx, (h[1] + h[3]) / 2 + dy) for h in holes) / max(1, len(holes))

    def shift(self, holes):
        """Best common offset, by a vote of hole-to-pad differences."""
        some = holes[::max(1, len(holes) // 40)]
        votes = Counter((round(a - h[0], 2), round(b - h[1], 2)) for h in some for a, b in self.pts)
        best = max(((self.fit(holes, *v), v) for v, _ in votes.most_common(5)), default=(0, (0, 0)))
        return best


class PadIndex:
    def __init__(self, g: Gerber):
        self.g, self.grid = g, {}
        for p in g.pads:
            x, y, s = p
            for i in range(math.floor((x - s.w / 2) / CELL), math.floor((x + s.w / 2) / CELL) + 1):
                for j in range(math.floor((y - s.h / 2) / CELL), math.floor((y + s.h / 2) / CELL) + 1):
                    self.grid.setdefault((i, j), []).append(p)

    def ring(self, h, r):
        """Best ring of a hole over all pads that contain its centre; None without a pad."""
        best = None
        for x, y, s in self.grid.get((math.floor((h[0] + h[2]) / 2 / CELL), math.floor((h[1] + h[3]) / 2 / CELL)), ()):
            if s.kind == "M":
                if any_prim(s.prims, (h[0] + h[2]) / 2 - x, (h[1] + h[3]) / 2 - y):
                    v = min(ring_by_probe(s, h[i] - x, h[i + 1] - y, r) for i in ({0, 2} if h[:2] != h[2:4] else {0}))
                else:
                    continue
            else:
                if s.ring((h[0] + h[2]) / 2 - x, (h[1] + h[3]) / 2 - y, 0) < 0:
                    continue
                v = min(s.ring(h[0] - x, h[1] - y, r), s.ring(h[2] - x, h[3] - y, r))
            best = v if best is None else max(best, v)
        return best

    def drawn(self, x, y):
        for x1, y1, x2, y2, w in self.g.lines:
            if min(x1, x2) - w <= x <= max(x1, x2) + w and min(y1, y2) - w <= y <= max(y1, y2) + w:
                d2 = (x2 - x1) ** 2 + (y2 - y1) ** 2
                t = max(0, min(1, ((x - x1) * (x2 - x1) + (y - y1) * (y2 - y1)) / d2)) if d2 else 0
                if math.hypot(x - x1 - t * (x2 - x1), y - y1 - t * (y2 - y1)) <= w / 2:
                    return True
        return any(in_poly(x, y, a) for a in self.g.areas)


def check(drills: list[tuple[str, str]], gerbers: list[Gerber], min_ring: float) -> dict:
    out, report = [], []

    def add(sev, rule, where, msg, at=None):
        out.append({"severity": sev, "rule": rule, "file": where, "message": msg, "at": at})
    centres = Centres([p for g in gerbers for p in g.pads])
    index = [PadIndex(g) for g in gerbers]
    every, placed = [], True
    for g in gerbers:
        for n in g.notes:
            add("warning", "not-read", g.name, n)
        if not g.pads:
            add("warning", "no-pads", g.name, "no flashed pads; pads may be drawn with strokes, so rings cannot be measured")
    fixed: dict = {}            # readings the pads proved wrong, for files without plated holes of the same export
    parsed = [(name, text, Drill(text, name)) for name, text in drills]
    for name, text, d in sorted(parsed, key=lambda p: all(t[1] is False for t in p[2].tools.values())):
        if not d.holes:
            add("warning", "no-holes", name, "no holes in this file")
            continue
        holes = [h for h in d.holes if d.tools.get(h[4], [0, None])[1] is not False]
        shift, own, drawn = (0.0, 0.0), centres.fit(holes), not centres.pts
        fit, missing = own, [k for k in ("unit", "zeros", "format") if not d.declared[k] and not (d.decimal and k != "unit")]
        if not holes and d.reading in fixed:
            add("warning", "format", name, f"no plated holes to test the format with; read as {reading_text(fixed[d.reading])} like the plated file")
            d = Drill(text, name, fixed[d.reading])
        if holes and centres.pts and own < 0.8:
            tests = [(r, Drill(text, name, r)) for r in readings(d)]
            plated = lambda t: [h for h in t.holes if t.tools.get(h[4], [0, None])[1] is not False]
            best = max(((centres.fit(plated(t)), -i) for i, (r, t) in enumerate(tests)))
            moved = (0, None, None)
            if best[0] < 0.6:           # not at its place in any reading: look for a common offset
                for i, (r, t) in enumerate(tests):
                    f, v = centres.shift(plated(t))
                    if f > moved[0] + 0.02 and len(holes) >= 4:
                        moved = (f, i, v)
            if moved[0] >= 0.6:
                fit, (r, d2), shift = moved[0], tests[moved[1]], moved[2]
            else:
                fit, (r, d2) = best[0], tests[-best[1]]
            if fit >= 0.6 and fit > own + 0.2:
                if r != d.reading and any(abs(a[k] - b[k]) > 1e-3 for a, b in zip(d.holes, d2.holes) for k in range(4)):
                    said = "the header does not say it" if missing else "the header is wrong"
                    add("warning" if missing else "error", "format", name, f"read as {reading_text(d.reading)} only {own:.0%} of the holes are on pads, read as {reading_text(r)} it is {fit:.0%}; {said}, set the format by hand at import or export again")
                    fixed[d.reading] = r
                d = d2
                if shift != (0.0, 0.0):
                    add("error", "offset", name, f"all holes are off by the same distance, move them by X{shift[0]:+.3f} Y{shift[1]:+.3f} mm; the two exports use different origins")
            elif own < 0.6 and all(any(ix.ring(h, 0) is not None or ix.drawn((h[0] + h[2]) / 2, (h[1] + h[3]) / 2) for ix in index) for h in holes):
                fit, drawn = own, True
                add("warning", "drawn-pads", name, f"only {own:.0%} of the holes are on flashed pads, the others are on drawn copper, where no ring is measured")
            elif own < 0.6:
                fit = own
                add("error", "no-fit", name, f"only {own:.0%} of the holes are on pads, and no other format or offset fits; wrong board, wrong revision or a mirrored export")
        if "unit" in missing:
            add("warning", "no-unit", name, "the file does not say inch or metric")
        if d.unread:
            add("warning", "not-read", name, f"{d.unread} lines are not understood, first: {d.unread_first[:30]}")
        ok = fit >= 0.6 or drawn or not holes
        n_plated = sum(d.tools.get(h[4], [0, None])[1] is True for h in d.holes)
        n_np = sum(d.tools.get(h[4], [0, None])[1] is False for h in d.holes)
        kinds = ", ".join(f"{n} {t}" for n, t in ((n_plated, "plated"), (n_np, "non-plated"), (len(d.holes) - n_plated - n_np, "not marked")) if n)
        report.append({"file": name, "holes": len(d.holes), "kinds": kinds, "reading": "decimal points, " + ("inch" if d.reading[0] else "mm") if d.decimal else reading_text(d.reading), "fit": round(fit, 3) if holes else None, "min_ring": None})
        rings = []
        for h in d.holes:
            h = (h[0] + shift[0], h[1] + shift[1], h[2] + shift[0], h[3] + shift[1], h[4])
            dia, plated = d.tools.get(h[4], [None, None])
            if not dia:
                add("error", "no-tool", name, f"tool T{h[4]} has no diameter", h[:2])
                continue
            every.append((*h[:4], dia, name))
            if not ok:
                placed = False
                continue
            got = [(g.name, ix.ring(h, dia / 2), ix) for g, ix in zip(gerbers, index)]
            what = f"{'slot' if h[:2] != h[2:4] else 'hole'} {dia:.3f} mm (T{h[4]})"
            if plated is False:
                if any(v is not None and v > 0.05 for _, v, _ in got):
                    add("warning", "npth-in-pad", name, f"{what} is non-plated but sits in a pad with a ring; it will not connect the layers", h[:2])
                continue
            bare = [n for n, v, ix in got if v is None and not ix.drawn((h[0] + h[2]) / 2, (h[1] + h[3]) / 2)]
            if plated is None and len(bare) == len(got):
                add("warning", "no-pad", name, f"{what} has no copper on any layer, probably a mounting hole; mark it non-plated", h[:2])
                continue
            for n in bare:
                add("error", "no-pad", name, f"{what} has no copper in {n}", h[:2])
            for n, v, _ in got:
                if v is None:
                    continue
                rings.append(v)
                if v < -1e-3:
                    add("error", "breakout", name, f"{what} cuts through the edge of its pad in {n}", h[:2])
                elif v < min_ring - 1e-3:
                    add("warning", "thin-ring", name, f"{what} leaves a ring of less than {min_ring} mm in {n}", h[:2])
        if rings:
            report[-1]["min_ring"] = round(min(rings), 3)
    # hole to hole, over all files: a second drill file often repeats holes of the first
    grid: dict = {}
    big = max((h[4] for h in every), default=1)
    size = max(big, 0.5)
    for n, h in enumerate(every):
        i, j = math.floor(h[0] / size), math.floor(h[1] / size)
        for o in (o for di in (-1, 0, 1) for dj in (-1, 0, 1) for o in grid.get((i + di, j + dj), ())):
            if h[:2] != h[2:4] or o[:2] != o[2:4]:
                continue            # slots are drilled as chains of overlapping holes
            dist = math.hypot(h[0] - o[0], h[1] - o[1])
            if dist < 0.01:
                add("warning", "double-hole", h[5], f"drilled twice, {o[4]:.3f} mm in {o[5]} and {h[4]:.3f} mm in {h[5]}", h[:2])
            elif dist < (h[4] + o[4]) / 2:
                add("warning", "overlap", h[5], f"overlaps another hole, {h[4]:.3f} and {o[4]:.3f} mm; the drill can break", h[:2])
        grid.setdefault((i, j), []).append(h)
    if len(gerbers) > 1 and every and placed:
        both = set.intersection(*({(round(x, 2), round(y, 2)) for x, y, s in g.pads if s.kind != "R"} for g in gerbers))
        near = Centres([((h[0] + h[2]) / 2, (h[1] + h[3]) / 2, 0) for h in every])
        for x, y in sorted(p for p in both if not near.hit(*p)):
            add("warning", "pad-without-hole", gerbers[0].name, "round pad at the same place on all copper layers, but no hole; a drill file may be missing", (x, y))
    return {"drills": report, "findings": out}


def grouped(findings):
    """One line per kind of finding with its first positions."""
    groups: dict = {}
    for f in findings:
        groups.setdefault((f["severity"], f["rule"], f["file"], f["message"]), []).append(f["at"])
    return groups


def load(paths) -> tuple[list, list]:
    drills, gerbers = [], []
    for p in paths:
        text = Path(p).read_bytes().decode("latin-1")
        name = Path(p).name
        try:
            if re.search(r"%\s*FS|\bADD\d\d", text):
                g = Gerber(text, name)
                if g.function and not g.function.startswith("Copper"):
                    raise ValueError(f"is not a copper layer but {g.function}")
                gerbers.append(g)
            elif re.search(r"^T\d+", text, re.M) and re.search(r"^[XYG].*\d", text, re.M) or re.search(r"^M48", text, re.M):
                drills.append((name, text))
            else:
                raise ValueError("neither a Gerber (RS-274X) nor an Excellon drill file")
        except ValueError as e:
            raise ValueError(f"{p}: {e}") from None
    if not drills or not gerbers:
        raise ValueError(f"{paths[0]}: need at least one drill file and one copper Gerber, got {len(drills)} and {len(gerbers)}")
    return drills, gerbers


def self_test() -> None:
    # Excellon: LZ means leading zeros are in the file, TZ trailing ones. 1.5 inch in 2.4 is 015 or 15000
    assert number("015", "L", 2, 4) == 1.5 and number("15000", "T", 2, 4) == 1.5 and number("-00500", "T", 2, 4) == -0.05 and number("+.25", "T", 2, 4) == 0.25
    # ring by hand: 1.6 mm pad with a 0.8 mm hole = 0.4; hole 0.3 off centre = 0.1; 2 x 1.2 mm pads = 0.2
    assert abs(Shape("C", 1.6, 1.6).ring(0, 0, 0.4) - 0.4) < 1e-9 and abs(Shape("C", 1.6, 1.6).ring(0.3, 0, 0.4) - 0.1) < 1e-9
    assert abs(Shape("R", 2, 1.2).ring(0, 0, 0.4) - 0.2) < 1e-9 and abs(Shape("O", 2, 1.2).ring(0.4, 0, 0.4) - 0.2) < 1e-9
    assert calc("$1x2-(0.5+$2)/2", {1: 3.0, 2: 1.5}) == 5.0
    # macro: a 2 mm square turned by 45 degrees still has 1 mm from the centre to each edge
    sq = macro_shape(["21,1,$1,$1,0,0,$2"], [2.0, 45.0], 1.0)
    assert abs(ring_by_probe(sq, 0, 0, 0.4) - 0.6) < 0.01 and ring_by_probe(sq, 5, 5, 0.4) == -0.4
    pts = [(10, 10), (12.5, 10), (15, 10), (15, 17.5), (30.25, 21), (42, 8.75)]

    def gerber(name="top.gbr", d=1.6, where=pts):
        return Gerber(f"%FSLAX46Y46*%\n%MOMM*%\n%ADD10C,{d}*%\nD10*\n" + "".join(f"X{round(x * 1e6)}Y{round(y * 1e6)}D03*\n" for x, y in where) + "M02*\n", name)

    def drill(fmt, header="METRIC,TZ,000.000", where=pts, dia="0.8"):
        return "M48\n" + header + f"\nT1C{dia}\n%\nT1\n" + "".join(f"X{fmt(x)}Y{fmt(y)}\n" for x, y in where) + "M30\n"
    tz = lambda v: str(round(v * 1000))
    lz = lambda v: f"{round(v * 1000):06d}".rstrip("0")

    def rules(text, *gs):
        r = check([("a.drl", text)], list(gs) or [gerber()], 0.13)
        return {f["rule"] for f in r["findings"]}, r
    got, r = rules(drill(tz))
    assert not got and r["drills"][0]["min_ring"] == 0.4 and r["drills"][0]["fit"] == 1, r
    # a file with only non-plated holes cannot be tested itself and follows the plated one
    r = check([("m-NPTH.drl", drill(tz, "METRIC,LZ,000.000", [(3, 27)])), ("a.drl", drill(tz, "METRIC,LZ,000.000"))], [gerber()], 0.13)
    assert [(f["file"], f["rule"]) for f in r["findings"]] == [("a.drl", "format"), ("m-NPTH.drl", "format")] and "trailing" in r["drills"][1]["reading"], r
    assert not rules(drill(lz, "METRIC,LZ,000.000"))[0]
    got, r = rules(drill(lz))               # zeros mode in the header is the wrong one
    assert got == {"format"} and "leading zeros kept" in r["findings"][0]["message"] and r["findings"][0]["severity"] == "error", r
    got, r = rules(drill(lambda v: f"{v:.3f}", where=[(x - 7, y + 3.5) for x, y in pts]))
    assert got == {"offset"} and "X+7.000 Y-3.500" in r["findings"][0]["message"], r
    assert rules(drill(tz, dia="1.5"))[0] == {"thin-ring"} and rules(drill(tz, dia="1.7"))[0] == {"breakout"}
    assert rules(drill(tz), gerber(), gerber("bot.gbr", where=pts[:-1]))[0] == {"no-pad"}
    assert rules(drill(tz, where=pts[:-1]), gerber(), gerber("bot.gbr"))[0] == {"pad-without-hole"}
    assert rules(drill(tz, where=pts + pts[:1]))[0] == {"double-hole"}
    # pads drawn with strokes are copper, but not measured; a comment with % must not swallow commands
    strokes = Gerber("G04 #@! %TF.Part,Single*\n%FSLAX46Y46*%%MOMM*%%ADD10C,1.6*%D10*" + "".join(f"X{x * 1000000:.0f}Y{y * 1000000:.0f}D02*X{x * 1000000 + 1:.0f}D01*" for x, y in pts), "s.gbr")
    assert rules(drill(tz), strokes)[0] == {"no-pads"}
    half = Gerber("%FSLAX46Y46*%%MOMM*%%ADD10C,1.6*%D10*" + "".join(f"X{x * 1000000:.0f}Y{y * 1000000:.0f}D02*X{x * 1000000 + 1:.0f}D01*" for x, y in pts[1:]) + "X10000000Y10000000D03*", "h.gbr")
    assert rules(drill(tz), half)[0] == {"drawn-pads"}
    # repeat code, slot with G85, routed slot: 1 + 2 + 1 + 1 holes
    d = Drill("M48\nMETRIC,TZ\nT1C1\n%\nT1\nX1000Y0\nR2X2500\nX0Y5000G85X2000Y5000\nG00X0Y9000\nM15\nG01X3000\nM16\nG05\nM30\n", "s")
    assert [h[:4] for h in d.holes] == [(1, 0, 1, 0), (3.5, 0, 3.5, 0), (6, 0, 6, 0), (0, 5, 2, 5), (0, 9, 3, 9)] and not d.unread, d.holes
    # malformed: a tool that is never defined; a Gerber without unit
    assert "no-tool" in rules("M48\nMETRIC,TZ\nT1C1\n%\nT7\nX10000Y10000\nM30\n")[0]
    try:
        Gerber("%FSLAX46Y46*%\nX1Y1D03*\n", "x")
        raise AssertionError("Gerber without unit accepted")
    except ValueError:
        pass
    print("self-test ok")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="*", metavar="FILE", help="drill files and outer copper Gerbers, in any order")
    ap.add_argument("--min-ring", type=float, default=0.13, metavar="MM", help="smallest ring your board house accepts (default 0.13)")
    ap.add_argument("--limit", type=int, default=3, help="positions to print per finding (default 3)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        self_test()
        return 0
    if not a.files:
        ap.error("at least one drill file and one copper Gerber are required")
    try:
        drills, gerbers = load(a.files)
    except OSError as e:
        print(f"error: {e.filename}: {e.strerror}", file=sys.stderr)
        return 2
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    r = check(drills, gerbers, a.min_ring)
    errors = sum(f["severity"] == "error" for f in r["findings"])
    if a.json:
        print(json.dumps(r, indent=2))
        return 1 if errors else 0
    for g in gerbers:
        print(f"{g.name}: {len(g.pads)} pads")
    for d in r["drills"]:
        fit = "" if d["fit"] is None else f", {d['fit']:.0%} on pads"
        ring = "" if d["min_ring"] is None else f", smallest ring {d['min_ring']:.3f} mm"
        print(f"{d['file']}: {d['holes']} holes ({d['kinds']}), {d['reading']}{fit}{ring}")
    for (sev, rule, name, msg), at in sorted(grouped(r["findings"]).items(), key=lambda x: x[0][0]):
        spots = [f"({p[0]:.3f}, {p[1]:.3f})" for p in at if p]
        more = f" and {len(spots) - a.limit} more" if len(spots) > a.limit else ""
        print(f"{name} [{sev}] {rule}: {msg}" + (f", at {' '.join(spots[:a.limit])}{more}" if spots else ""))
    print(f"{errors} errors, {len(r['findings']) - errors} warnings")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
