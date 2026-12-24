#!/usr/bin/env python3
"""List the real occurrences in an iCalendar file and lint its recurrence and time zone data.

Usage: ics_audit.py [--from DATE] [--to DATE] [--tz ZONE] [--limit N] [--json] FILE.ics

Exit: 0 no error finding, 1 error finding(s), 2 unreadable input.
"""
from __future__ import annotations

import argparse
import calendar
import json
import re
import sys
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

DAYS = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]
UTC = ZoneInfo("UTC")
LINE = re.compile(r'^([A-Za-z0-9-]+)((?:;[A-Za-z0-9-]+=(?:"[^"]*"|[^";:,]*)(?:,(?:"[^"]*"|[^";:,]*))*)*):(.*)$', re.S)
PARAM = re.compile(r';([A-Za-z0-9-]+)=((?:"[^"]*"|[^";:])*)')
DUR = re.compile(r"^([+-])?P(?:(\d+)W)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?$")
KNOWN = {"FREQ", "INTERVAL", "COUNT", "UNTIL", "BYDAY", "BYMONTHDAY", "BYMONTH", "BYSETPOS", "WKST"}
FAR = datetime(9000, 1, 1)


class Component:
    def __init__(self, kind: str, line: int):
        self.kind, self.line = kind, line
        self.props: list[tuple[str, dict, str, int]] = []
        self.children: list[Component] = []

    def get(self, name: str):
        return next((p for p in self.props if p[0] == name), None)

    def all(self, name: str):
        return [p for p in self.props if p[0] == name]

    def text(self, name: str) -> str:
        p = self.get(name)
        return re.sub(r"\\(.)", lambda m: " " if m[1] in "nN" else m[1], p[2]).strip() if p else ""


def parse(data: bytes, add) -> Component:
    """Unfold on bytes: a fold may split a UTF-8 character."""
    logical: list[tuple[int, bytes]] = []
    for n, raw in enumerate(re.split(rb"\r\n|\n|\r", data.removeprefix(b"\xef\xbb\xbf")), 1):
        if raw[:1] in (b" ", b"\t") and logical:
            logical[-1] = (logical[-1][0], logical[-1][1] + raw[1:])
        elif raw.strip():
            logical.append((n, raw))
    root = Component("ROOT", 0)
    stack = [root]
    for n, raw in logical:
        s = raw.decode("utf-8", "replace")
        m = LINE.match(s)
        if not m:
            add("error", "bad-line", n, f"not a property, a line break inside a text must be written \\n: {s[:50]}")
            continue
        name, value = m[1].upper(), m[3]
        if name == "BEGIN":
            c = Component(value.strip().upper(), n)
            stack[-1].children.append(c)
            stack.append(c)
        elif name == "END":
            if len(stack) < 2 or stack[-1].kind != value.strip().upper():
                add("error", "bad-nesting", n, f"END:{value.strip()} closes {stack[-1].kind}")
            if len(stack) > 1:
                stack.pop()
        else:
            stack[-1].props.append((name, {k.upper(): v.strip('"') for k, v in PARAM.findall(m[2])}, value.strip(), n))
    if len(stack) > 1:
        add("error", "bad-nesting", stack[-1].line, f"{stack[-1].kind} is never closed, the file may be cut off")
    return root


def parse_time(s: str) -> tuple[str, datetime]:
    """-> (kind, wall time); kind is date, float or utc."""
    if re.fullmatch(r"\d{8}", s):
        return "date", datetime.strptime(s, "%Y%m%d")
    m = re.fullmatch(r"(\d{8}T\d{6})(Z?)", s)
    if not m:
        raise ValueError(f"not a date or time: {s!r}")
    return "utc" if m[2] else "float", datetime.strptime(m[1], "%Y%m%dT%H%M%S")


def parse_offset(s: str) -> timedelta:
    m = re.fullmatch(r"([+-])(\d\d)(\d\d)(\d\d)?", s)
    if not m:
        raise ValueError(f"not a UTC offset: {s!r}")
    d = timedelta(hours=int(m[2]), minutes=int(m[3]), seconds=int(m[4] or 0))
    return -d if m[1] == "-" else d


def parse_duration(s: str) -> tuple[timedelta, timedelta]:
    """-> (nominal days, exact time): P1D keeps the wall time over a clock change, PT24H does not."""
    m = DUR.match(s)
    if not m or not any(m.groups()[1:]):
        raise ValueError(f"not a duration: {s!r}")
    w, d, h, mi, sec = (int(x or 0) for x in m.groups()[1:])
    sign = -1 if m[1] == "-" else 1
    return sign * timedelta(days=7 * w + d), sign * timedelta(hours=h, minutes=mi, seconds=sec)


def parse_rule(s: str) -> dict:
    r: dict = {}
    for part in filter(None, s.split(";")):
        k, eq, v = part.partition("=")
        if not eq:
            raise ValueError(f"RRULE part without '=': {part!r}")
        r[k.upper()] = v.upper()
    for k in ("INTERVAL", "COUNT"):
        if k in r:
            r[k] = int(r[k])
            if r[k] < 1:
                raise ValueError(f"{k} must be 1 or more")
    for k in ("BYMONTHDAY", "BYMONTH", "BYSETPOS"):
        if k in r:
            r[k] = [int(x) for x in r[k].split(",")]
    if "BYDAY" in r:
        r["BYDAY"] = [(int(m[1] or 0), DAYS.index(m[2])) if (m := re.fullmatch(r"([+-]?\d+)?(MO|TU|WE|TH|FR|SA|SU)", x)) else _bad(x)
                      for x in r["BYDAY"].split(",")]
    if r.get("WKST", "MO") not in DAYS:
        _bad(r["WKST"])
    if "FREQ" not in r:
        raise ValueError("RRULE without FREQ")
    return r


def _bad(x):
    raise ValueError(f"not a weekday: {x!r}")


def unsupported(r: dict) -> str:
    extra = sorted(set(r) - KNOWN)
    return "FREQ=" + r["FREQ"] if r["FREQ"] not in ("DAILY", "WEEKLY", "MONTHLY", "YEARLY") else extra[0] if extra else ""


def month_days(r: dict, y: int, m: int, default: int | None) -> set[date]:
    size = calendar.monthrange(y, m)[1]
    days = set(range(1, size + 1))
    if "BYMONTHDAY" in r:
        days &= {d if d > 0 else size + 1 + d for d in r["BYMONTHDAY"]}
    elif "BYDAY" not in r and default:
        days &= {default}
    if "BYDAY" in r:
        days &= {d for d in days for n, wd in r["BYDAY"] if date(y, m, d).weekday() == wd
                 and (n == 0 or n == (d - 1) // 7 + 1 or n == -((size - d) // 7 + 1))}
    return {date(y, m, d) for d in days}


def rule_dates(r: dict, start: datetime):
    """Yield the wall times of a rule from `start` on, without COUNT and UNTIL."""
    step, freq, d0 = r.get("INTERVAL", 1), r["FREQ"], start.date()
    months, wkst = r.get("BYMONTH"), DAYS.index(r.get("WKST", "MO"))
    i = 0
    empty = 0
    patience = {"DAILY": 22000, "WEEKLY": 3200}.get(freq, 800)      # over 60 years; February 30 never matches
    while empty < patience:
        try:
            if freq == "DAILY":
                d = d0 + timedelta(days=i * step)
                size = calendar.monthrange(d.year, d.month)[1]
                ok = ((not months or d.month in months) and ("BYDAY" not in r or d.weekday() in {w for _, w in r["BYDAY"]})
                      and ("BYMONTHDAY" not in r or {d.day, d.day - size - 1} & set(r["BYMONTHDAY"])))
                got = {d} if ok else set()
            elif freq == "WEEKLY":
                w0 = d0 - timedelta(days=(d0.weekday() - wkst) % 7) + timedelta(weeks=i * step)
                want = {w for _, w in r["BYDAY"]} if "BYDAY" in r else {d0.weekday()}
                got = {d for k in range(7) if (d := w0 + timedelta(days=k)).weekday() in want and (not months or d.month in months)}
            elif freq == "MONTHLY":
                y, m = divmod(d0.year * 12 + d0.month - 1 + i * step, 12)
                got = month_days(r, y, m + 1, d0.day) if not months or m + 1 in months else set()
            else:
                y = d0.year + i * step
                if "BYDAY" in r and not months:         # 20MO counts within the year
                    a, b = date(y, 1, 1), date(y, 12, 31)
                    got = {d for k in range((b - a).days + 1) for n, wd in r["BYDAY"] if (d := a + timedelta(days=k)).weekday() == wd
                           and (n == 0 or n == k // 7 + 1 or n == -((b - d).days // 7 + 1))}
                    if "BYMONTHDAY" in r:
                        got &= set().union(*(month_days({"BYMONTHDAY": r["BYMONTHDAY"]}, y, m, None) for m in range(1, 13)))
                else:
                    span = months or (range(1, 13) if "BYMONTHDAY" in r else [d0.month])
                    got = set().union(*(month_days(r, y, m, d0.day) for m in span))
        except (ValueError, OverflowError):     # past year 9999
            return
        i += 1
        out = sorted(got)
        if "BYSETPOS" in r:
            out = sorted({out[p - 1 if p > 0 else p] for p in r["BYSETPOS"] if p and abs(p) <= len(out)})
        empty = 0 if out else empty + 1
        for d in out:
            if d >= d0:
                yield datetime.combine(d, start.time())


class Zone:
    """A zone from the file's VTIMEZONE, else from the system's IANA data."""

    def __init__(self, name: str, comp: Component | None, last_year: int):
        self.name, self.trans = name, []
        self.iana = None
        for cand in (name, "/".join(name.split("/")[-2:])):     # also /mozilla.org/20050126_1/Europe/Berlin
            try:
                self.iana = self.iana or ZoneInfo(cand)
            except (KeyError, ValueError, OSError):
                pass
        for obs in comp.children if comp else []:
            start = parse_time(obs.get("DTSTART")[2])[1]
            frm, to = parse_offset(obs.get("TZOFFSETFROM")[2]), parse_offset(obs.get("TZOFFSETTO")[2])
            onsets = {start} | {parse_time(v)[1] for p in obs.all("RDATE") for v in p[2].split(",")}
            if rr := obs.get("RRULE"):
                r = parse_rule(rr[2])
                until = parse_time(r["UNTIL"]) if "UNTIL" in r else None
                for k, w in enumerate(rule_dates(r, start)):
                    if w.year > last_year or k >= r.get("COUNT", 10**6) or until and (w - frm if until[0] == "utc" else w) > until[1]:
                        break
                    onsets.add(w)
            self.trans += [(w - frm, frm, to) for w in onsets]
        self.trans.sort()
        self.known = bool(self.trans or self.iana)

    def offset(self, wall: datetime, iana=False) -> timedelta:
        """Offset for a wall time. Inside a gap or an overlap the offset before the change counts (RFC 5545 3.3.5)."""
        if iana or not self.trans:
            return wall.replace(tzinfo=self.iana or UTC).utcoffset()
        off = self.trans[0][1]
        for at, frm, to in self.trans:
            if at + max(frm, to) > wall:
                break
            off = to
        return off

    def utc(self, wall: datetime) -> datetime:
        return wall - self.offset(wall)

    def local(self, utc: datetime) -> datetime:
        if not self.trans:
            return utc.replace(tzinfo=UTC).astimezone(self.iana or UTC).replace(tzinfo=None)
        off = self.trans[0][1]
        for at, _, to in self.trans:
            if at > utc:
                break
            off = to
        return utc + off


class Audit:
    def __init__(self, data: bytes, frm=None, to=None, view=None):
        self.findings: list[dict] = []
        self.occurrences: list[dict] = []
        self.root = parse(data, self.add)
        self.cals = [c for c in self.root.children if c.kind == "VCALENDAR"]
        if not self.cals:
            raise ValueError("no VCALENDAR in the file")
        self.events = [e for c in self.cals for e in c.children if e.kind == "VEVENT"]
        self.view = Zone(view, None, 0) if view else None
        if view and not self.view.known:
            raise ValueError(f"unknown time zone {view}")
        starts = []
        for e in self.events:
            try:
                starts.append(parse_time(e.get("DTSTART")[2])[1])
            except (TypeError, ValueError):
                pass
        self.frm = frm or (min(starts) if starts else datetime(2000, 1, 1)).replace(hour=0, minute=0, second=0)
        self.to = (to or self.frm + timedelta(days=365)) + timedelta(days=1)
        self.zones: dict[str, Zone] = {}
        self.vtz = {}
        for c in self.cals:
            for z in c.children:
                if z.kind == "VTIMEZONE" and z.get("TZID"):
                    self.vtz[z.get("TZID")[2]] = z
            wr = c.get("X-WR-TIMEZONE")
            if wr and not self.view and (z := Zone(wr[2], None, 0)).known:
                self.cal_zone = z
        by_uid: dict[str, list[Component]] = {}
        for i, e in enumerate(self.events):
            for need in ("UID", "DTSTAMP", "DTSTART"):
                if not e.get(need):
                    self.add("error", "missing-property", e.line, f"{e.text('SUMMARY') or 'event'} has no {need}, strict importers reject the event")
            by_uid.setdefault(e.text("UID") or f"\0{i}", []).append(e)
        for group in by_uid.values():
            self.series(group)
        self.occurrences.sort(key=lambda o: (o["sort"], o["summary"]))
        self.findings.sort(key=lambda f: f["line"])

    cal_zone = None

    def add(self, severity, rule, line, message):
        f = {"severity": severity, "rule": rule, "line": line, "message": message}
        if f not in self.findings:
            self.findings.append(f)

    def zone(self, tzid: str, line: int) -> Zone:
        if tzid not in self.zones:
            comp = self.vtz.get(tzid)
            try:
                z = Zone(tzid, comp, self.to.year + 1)
            except (ValueError, TypeError) as e:
                self.add("error", "bad-vtimezone", comp.line, f"{tzid}: {'a required property is missing' if isinstance(e, TypeError) else e}")
                z = Zone(tzid, None, 0)
            self.zones[tzid] = z
            if not z.known:
                self.add("error", "unknown-tzid", line, f"{tzid} has no VTIMEZONE in the file and is not an IANA name, so each client guesses; read as UTC here")
            elif not comp:
                self.add("warning", "no-vtimezone", line, f"{tzid} has no VTIMEZONE in the file; clients that do not know the name use another zone")
        return self.zones[tzid]

    def moment(self, prop, value=None):
        """-> (kind, wall, zone). kind zone means the wall time belongs to a TZID."""
        kind, wall = parse_time(value or prop[2])
        tzid = prop[1].get("TZID")
        if kind == "float" and tzid:
            return "zone", wall, self.zone(tzid, prop[3])
        return kind, wall, None

    @staticmethod
    def key(m):
        kind, wall, zone = m
        return ("U", wall if kind == "utc" else zone.utc(wall)) if kind in ("utc", "zone") else (kind[0].upper(), wall)

    def series(self, group: list[Component]):
        masters = [e for e in group if not e.get("RECURRENCE-ID") and e.get("DTSTART")]
        overrides = [e for e in group if e.get("RECURRENCE-ID") and e.get("DTSTART")]
        if len(masters) > 1:
            seqs = [int(q) if (q := e.text("SEQUENCE")).isdigit() else 0 for e in masters]
            self.add("error", "duplicate-uid", masters[1].line, f"{masters[1].text('SUMMARY')} has the same UID as {masters[0].text('SUMMARY')} (line {masters[0].line}); clients keep only one of them"
                     + (f", the one with SEQUENCE {max(seqs)} is listed here" if len(set(seqs)) > 1 else ""))
            masters = [e for e, q in zip(masters, seqs) if q == max(seqs)]
        replaced: dict = {}
        for e in overrides:
            try:
                p = e.get("RECURRENCE-ID")
                if "RANGE" in p[1]:
                    self.add("warning", "not-expanded", p[3], "RANGE=THISANDFUTURE is applied to this one occurrence only")
                replaced[self.key(self.moment(p))] = [e, p, False]
            except ValueError as err:
                self.add("error", "bad-value", e.line, str(err))
        for e in masters:
            try:
                self.expand(e, replaced)
            except ValueError as err:
                self.add("error", "bad-value", e.line, f"{e.text('SUMMARY')}: {err}")
        for e, p, used in replaced.values():
            if masters and not used:
                self.add("error", "orphan-override", p[3], f"{e.text('SUMMARY')}: RECURRENCE-ID {p[2]} is no start time of the series, so clients show the changed event in addition to the original or drop it")
            try:
                self.emit(e, self.moment(e.get("DTSTART")), "changed")
            except ValueError as err:
                self.add("error", "bad-value", e.line, f"{e.text('SUMMARY')}: {err}")

    def expand(self, e: Component, replaced: dict):
        dt, name = e.get("DTSTART"), e.text("SUMMARY")
        kind, start, zone = first = self.moment(dt)
        exdates = [(p, v, self.moment(p, v)) for p in e.all("EXDATE") for v in p[2].split(",")]
        rdates = []
        for p in e.all("RDATE"):
            if p[1].get("VALUE") == "PERIOD":
                self.add("warning", "not-expanded", p[3], "RDATE periods are listed with the normal length of the event")
            rdates += [self.moment(p, v.split("/")[0]) for v in p[2].split(",")]
        # look past the window as far as an exception points, or it could not be checked
        slack = timedelta(days=2)
        horizon = max([self.to] + [m[1] for _, _, m in exdates] + [k[1] for k in replaced]) + slack
        walls = [start]
        if rr := e.get("RRULE"):
            walls = self.rule_walls(e, rr, first, horizon)
        moments = {self.key((kind, w, zone)): (kind, w, zone) for w in walls} | {self.key(m): m for m in rdates}
        for p, v, m in exdates:
            if self.key(m) in moments:
                moments[self.key(m)] = None
                continue
            day = [w for w in walls if w.date() == m[1].date()]
            if (m[0] == "date") != (kind == "date"):
                want = "a date" if kind == "date" else "the start time"
                self.add("error", "exdate-type", p[3], f"{name}: EXDATE {v} must be {want} like DTSTART; it removes nothing")
            elif day:
                self.add("error", "exdate-no-match", p[3], f"{name}: EXDATE {v} is another moment than the occurrence at {day[0]:%Y-%m-%d %H:%M}; it removes nothing")
            else:
                self.add("warning", "exdate-no-match", p[3], f"{name}: EXDATE {v} is no occurrence of the series")
        seen_offsets = set()
        view = self.view or self.cal_zone
        for k, m in moments.items():
            if k in replaced:
                replaced[k][2] = True
            elif m:
                self.emit(e, m, "")
                if kind == "utc" and view and self.frm <= m[1] < self.to:
                    seen_offsets.add(view.local(m[1]) - m[1])
        if len(seen_offsets) > 1:
            self.add("warning", "utc-recurrence", dt[3], f"{name}: repeats at a fixed UTC time, so the time in {view.name} changes with daylight saving; use DTSTART;TZID={view.name}")

    def rule_walls(self, e, rr, first, horizon) -> list[datetime]:
        kind, start, zone = first
        name, line = e.text("SUMMARY"), rr[3]
        try:
            r = parse_rule(rr[2])
        except ValueError as err:
            self.add("error", "bad-rule", line, f"{name}: {err}; only the first occurrence is listed")
            return [start]
        if len(e.all("RRULE")) > 1:
            self.add("error", "two-rules", line, f"{name}: more than one RRULE; only the first is used here, clients differ")
        if what := unsupported(r):
            self.add("warning", "not-expanded", line, f"{name}: {what} is not supported here, only the first occurrence is listed")
            return [start]
        if "COUNT" in r and "UNTIL" in r:
            self.add("error", "until-and-count", line, f"{name}: COUNT and UNTIL exclude each other")
        fits = lambda w: True
        if "UNTIL" in r:
            ukind, until = parse_time(r["UNTIL"])
            if ukind == "date" and kind != "date":
                self.add("error", "until-type", line, f"{name}: UNTIL={r['UNTIL']} is a date but DTSTART has a time; clients differ on whether that day is included (it is here)")
                until += timedelta(days=1, seconds=-1)
            elif ukind != "date" and kind == "date":
                self.add("error", "until-type", line, f"{name}: UNTIL must be a date like DTSTART")
            elif ukind == "float" and kind != "float":
                self.add("error", "until-type", line, f"{name}: UNTIL must be in UTC (with Z) when DTSTART has a time zone; read as local time here")
            elif ukind == "utc" and kind == "float":
                self.add("error", "until-type", line, f"{name}: UNTIL must have no Z when DTSTART has no time zone")
            as_utc = ukind == "utc" and kind in ("utc", "zone")
            fits = lambda w: (zone.utc(w) if as_utc and zone else w) <= until
        monthly = "BYDAY" not in r and (r.get("BYMONTHDAY") or [start.day])
        if monthly and r["FREQ"] == "MONTHLY" and min(monthly) > 28:
            self.add("warning", "skipped-months", line, f"{name}: months without day {min(monthly)} have no occurrence, nothing moves to the last day; BYMONTHDAY=-1 is the last day")
        if monthly and r["FREQ"] == "YEARLY" and set(monthly) == {29} and (r.get("BYMONTH") or [start.month]) == [2]:
            self.add("warning", "skipped-months", line, f"{name}: February 29 exists only in leap years")
        walls: list[datetime] = []
        for w in rule_dates(r, start):
            if not walls and w != start:
                self.add("warning", "start-not-in-rule", line, f"{name}: DTSTART {start:%a %Y-%m-%d} does not follow the RRULE, clients differ on whether to show it (it is listed and counted here)")
                walls.append(start)
            if len(walls) >= r.get("COUNT", 10**9) or w > horizon:
                break
            if not fits(w):
                if walls and re.fullmatch(r"\d{8}T000000Z", r["UNTIL"]) and w.date() == until.date():
                    self.add("warning", "until-cuts-last-day", line, f"{name}: UNTIL={r['UNTIL']} is the first second of that day in UTC, so the occurrence at {w:%Y-%m-%d %H:%M} is dropped")
                break
            walls.append(w)
        else:
            if not walls:       # not reached if the series only starts after the window
                self.add("error", "empty-rule", line, f"{name}: the RRULE has no occurrence, only DTSTART is listed")
                walls = [start]
        return walls

    def emit(self, e: Component, m, note: str):
        kind, wall, zone = m
        dt, end, dur, name = e.get("DTSTART"), e.get("DTEND"), e.get("DURATION"), e.text("SUMMARY")
        days = exact = timedelta(0)
        if end:
            ekind, ewall, ezone = em = self.moment(end)
            sm = self.moment(dt)
            if (ekind == "date") != (kind == "date"):
                self.add("error", "end-type", end[3], f"{name}: DTSTART and DTEND must both be dates or both be times")
                return
            if kind == "date":
                days = ewall - sm[1]
                if days == timedelta(0):
                    self.add("error", "all-day-end", end[3], f"{name}: DTEND is the first day after the event, not the last day; equal to DTSTART it is an event of no length")
                    days = timedelta(days=1)
            elif (ekind == "float") != (kind == "float"):
                self.add("error", "end-type", end[3], f"{name}: only one of DTSTART and DTEND has a time zone")
                exact = ewall - sm[1]
            else:
                exact = self.key(em)[1] - self.key(sm)[1]
            if days + exact < timedelta(0):
                self.add("error", "end-before-start", end[3], f"{name}: DTEND is before DTSTART")
        elif dur:
            days, exact = parse_duration(dur[2])
        elif kind == "date":
            days = timedelta(days=1)
        else:
            self.add("warning", "no-end", dt[3], f"{name}: no DTEND and no DURATION, the event has no length")
        if not self.frm <= wall < self.to:
            return
        if kind == "date":
            last = wall + max(days, timedelta(days=1)) - timedelta(days=1)
            shown = f"{wall:%Y-%m-%d %a} all day" + (f" to {last:%Y-%m-%d %a} ({(last - wall).days + 1} days)" if last > wall else "")
            row = {"start": f"{wall:%Y-%m-%d}", "last_day": f"{last:%Y-%m-%d}", "sort": wall}
        else:
            if zone and zone.trans and zone.iana and zone.offset(wall) != zone.offset(wall, iana=True):
                a, b = (utc_text(x) for x in (zone.offset(wall), zone.offset(wall, iana=True)))
                line = self.vtz[zone.name].line
                if not any(f["rule"] == "vtimezone-differs" and f["line"] == line for f in self.findings):
                    self.add("error", "vtimezone-differs", line, f"{zone.name}: on {wall:%Y-%m-%d} the VTIMEZONE says {a}, the current IANA data says {b}; clients that know the name show another time than those that use the file")
            if days == timedelta(0) and exact and exact % timedelta(days=1) == timedelta(0) and wall.hour == wall.minute == 0:
                self.add("warning", "timed-all-day", dt[3], f"{name}: runs from midnight to midnight with a time; people in other zones see it on two days. Use VALUE=DATE")
            if kind == "float":
                self.add("warning", "floating-time", dt[3], f"{name}: no TZID and no Z, so it is at {wall:%H:%M} in every viewer's own zone")
                a, b, off = wall, wall + days + exact, "floating"
            else:
                z = zone or Zone("UTC", None, 0)
                begin = z.utc(wall)
                stop = z.utc(wall + days) + exact
                show = self.view or (zone or self.cal_zone or z)
                a, b = show.local(begin), show.local(stop)
                off = utc_text(a - begin)
            shown = f"{a:%Y-%m-%d %a %H:%M}-" + (f"{b:%H:%M}" if b.date() == a.date() else f"{b:%m-%d %H:%M}") + f" {off}"
            row = {"start": a.isoformat(), "end": b.isoformat(), "offset": off, "sort": a}
        if e.text("STATUS").upper() == "CANCELLED":
            note = "cancelled"
        self.occurrences.append(row | {"summary": name, "uid": e.text("UID"), "note": note, "shown": shown})


def utc_text(off: timedelta) -> str:
    s = int(off.total_seconds())
    return f"{'-' if s < 0 else '+'}{abs(s) // 3600:02d}:{abs(s) % 3600 // 60:02d}"


def self_test() -> None:
    def cal(*lines, head=()):
        return "\r\n".join(["BEGIN:VCALENDAR", *head, "BEGIN:VEVENT", "UID:a", "DTSTAMP:19970101T000000Z", "SUMMARY:E", *lines, "END:VEVENT", "END:VCALENDAR", ""]).encode()

    def starts(rule, start="19970902T090000", to="20010101", extra=()):
        a = Audit(cal(f"DTSTART;TZID=America/New_York:{start}", "DURATION:PT1H", f"RRULE:{rule}", *extra), to=datetime.strptime(to, "%Y%m%d"))
        return [o["start"][2:10].replace("-", "") for o in a.occurrences], {f["rule"] for f in a.findings} - {"no-vtimezone"}

    # Expected dates: the examples printed in RFC 5545, section 3.8.5.3
    rfc = [
        ("FREQ=DAILY;INTERVAL=10;COUNT=5", "19970902T090000", "970902 970912 970922 971002 971012"),
        ("FREQ=WEEKLY;UNTIL=19971007T000000Z;WKST=SU;BYDAY=TU,TH", "19970902T090000", "970902 970904 970909 970911 970916 970918 970923 970925 970930 971002"),
        ("FREQ=WEEKLY;INTERVAL=2;COUNT=8;WKST=SU;BYDAY=TU,TH", "19970902T090000", "970902 970904 970916 970918 970930 971002 971014 971016"),
        ("FREQ=WEEKLY;INTERVAL=2;COUNT=4;BYDAY=TU,SU;WKST=MO", "19970805T090000", "970805 970810 970819 970824"),
        ("FREQ=WEEKLY;INTERVAL=2;COUNT=4;BYDAY=TU,SU;WKST=SU", "19970805T090000", "970805 970817 970819 970831"),
        ("FREQ=MONTHLY;INTERVAL=2;COUNT=10;BYDAY=1SU,-1SU", "19970907T090000", "970907 970928 971102 971130 980104 980125 980301 980329 980503 980531"),
        ("FREQ=MONTHLY;COUNT=6;BYDAY=-2MO", "19970922T090000", "970922 971020 971117 971222 980119 980216"),
        ("FREQ=MONTHLY;COUNT=10;BYMONTHDAY=1,-1", "19970930T090000", "970930 971001 971031 971101 971130 971201 971231 980101 980131 980201"),
        ("FREQ=MONTHLY;COUNT=3;BYDAY=TU,WE,TH;BYSETPOS=3", "19970904T090000", "970904 971007 971106"),
        ("FREQ=YEARLY;BYDAY=20MO;COUNT=3", "19970519T090000", "970519 980518 990517"),
        ("FREQ=YEARLY;INTERVAL=4;BYMONTH=11;BYDAY=TU;BYMONTHDAY=2,3,4,5,6,7,8;COUNT=2", "19961105T090000", "961105 001107"),
        ("FREQ=MONTHLY;BYMONTHDAY=15,30;COUNT=5", "20070115T090000", "070115 070130 070215 070315 070330"),
    ]
    for rule, start, want in rfc:
        got = starts(rule, start, "20100101")
        assert got[0] == want.split() and got[1] == ({"until-cuts-last-day"} if "T000000Z" in rule else set()), (rule, got)
    # wall time stays 09:00 over the clock change of 1997-10-26, so the offset moves from -04:00 to -05:00
    a = Audit(cal("DTSTART;TZID=America/New_York:19971025T090000", "DURATION:PT1H", "RRULE:FREQ=DAILY;COUNT=2"))
    assert [(o["start"][11:16], o["offset"]) for o in a.occurrences] == [("09:00", "-04:00"), ("09:00", "-05:00")]
    # 02:30 does not exist on 2007-03-11 in New York: RFC 5545 3.3.5 reads it as 03:30 -04:00; 01:30 on 2007-11-04 is the first one, -04:00
    ny = Zone("America/New_York", None, 0)
    assert ny.utc(datetime(2007, 3, 11, 2, 30)) == datetime(2007, 3, 11, 7, 30) and ny.utc(datetime(2007, 11, 4, 1, 30)) == datetime(2007, 11, 4, 5, 30)
    # the same from a VTIMEZONE, and a P1D that is 23 hours long
    vtz = ("BEGIN:VTIMEZONE", "TZID:Custom", "BEGIN:DAYLIGHT", "DTSTART:20070311T020000", "RRULE:FREQ=YEARLY;BYMONTH=3;BYDAY=2SU", "TZOFFSETFROM:-0500", "TZOFFSETTO:-0400", "END:DAYLIGHT",
           "BEGIN:STANDARD", "DTSTART:20071104T020000", "RRULE:FREQ=YEARLY;BYMONTH=11;BYDAY=1SU", "TZOFFSETFROM:-0400", "TZOFFSETTO:-0500", "END:STANDARD", "END:VTIMEZONE")
    a = Audit(cal("DTSTART;TZID=Custom:20070310T120000", "DURATION:P1D", head=vtz))
    z = a.zones["Custom"]
    assert z.utc(datetime(2007, 3, 11, 2, 30)) == datetime(2007, 3, 11, 7, 30) and z.utc(datetime(2007, 11, 4, 1, 30)) == datetime(2007, 11, 4, 5, 30)
    assert z.utc(datetime(2008, 3, 9, 3, 0)) == datetime(2008, 3, 9, 7, 0) and a.occurrences[0]["end"] == "2007-03-11T12:00:00" and not a.findings, a.findings
    # traps: UNTIL at midnight UTC, a date as EXDATE, an EXDATE in UTC that is right, day 31
    assert starts("FREQ=DAILY;UNTIL=19970904T000000Z") == (["970902", "970903"], {"until-cuts-last-day"})
    assert starts("FREQ=DAILY;COUNT=2", extra=("EXDATE;VALUE=DATE:19970903",)) == (["970902", "970903"], {"exdate-type"})
    assert starts("FREQ=DAILY;COUNT=3", extra=("EXDATE:19970903T130000Z",)) == (["970902", "970904"], set())
    assert starts("FREQ=MONTHLY;COUNT=3", "19970131T090000") == (["970131", "970331", "970531"], {"skipped-months"})
    # all-day: DTEND is exclusive, so 24 to 27 is three days; folded UTF-8 character
    a = Audit(cal("DTSTART;VALUE=DATE:20261224", "DTEND;VALUE=DATE:20261227").replace("SUMMARY:E".encode(), b"SUMMARY:\xc3\r\n \xbc"))
    assert a.occurrences[0]["last_day"] == "2026-12-26" and a.occurrences[0]["summary"] == "\u00fc" and not a.findings
    # malformed: bare line break in a text, impossible date
    assert {f["rule"] for f in Audit(cal("DTSTART:20260230T100000Z", "DESCRIPTION:one", "two")).findings} == {"bad-line", "bad-value"}
    # Wednesday, June 2 comes first in 2027, 1607 days after the start (calendar)
    assert starts("FREQ=DAILY;BYMONTH=6;BYDAY=WE;BYMONTHDAY=2;COUNT=2", "20230107T090000", "20280101") == (["230107", "270602"], {"start-not-in-rule"})
    assert starts("FREQ=YEARLY;BYMONTH=2;BYMONTHDAY=30") == (["970902"], {"empty-rule"})
    # seen in real exports: an empty RRULE and COUNT=-1. The event itself must stay in the list
    assert [starts(x) for x in ("", "FREQ=DAILY;COUNT=-1")] == [(["970902"], {"bad-rule"})] * 2
    try:
        Audit(b"hello")
        raise AssertionError("no VCALENDAR accepted")
    except ValueError:
        pass
    print("self-test ok")


def day(s: str) -> datetime:
    return datetime.strptime(s, "%Y-%m-%d")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file", nargs="?")
    ap.add_argument("--from", dest="frm", type=day, metavar="DATE", help="first day (default: earliest DTSTART)")
    ap.add_argument("--to", type=day, metavar="DATE", help="last day (default: 365 days after --from)")
    ap.add_argument("--tz", help="show all times in this IANA zone (default: the zone of each event)")
    ap.add_argument("--limit", type=int, default=60, help="occurrences to print (default 60)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        self_test()
        return 0
    if not a.file:
        ap.error("FILE.ics is required")
    try:
        with open(a.file, "rb") as f:
            audit = Audit(f.read(), a.frm, a.to, a.tz)
    except OSError as e:
        print(f"error: {a.file}: {e.strerror}", file=sys.stderr)
        return 2
    except ValueError as e:
        print(f"error: {a.file}: {e}", file=sys.stderr)
        return 2
    errors = sum(f["severity"] == "error" for f in audit.findings)
    occ = audit.occurrences
    if a.json:
        print(json.dumps({"occurrences": [{k: v for k, v in o.items() if k not in ("sort", "shown")} for o in occ], "findings": audit.findings}, indent=2, ensure_ascii=False))
        return 1 if errors else 0
    print(f"{audit.frm:%Y-%m-%d} to {audit.to - timedelta(days=1):%Y-%m-%d}, times in {a.tz or 'the zone of each event'}")
    for o in occ[:a.limit]:
        print(f"  {o['shown']}  {o['summary']}" + (f" [{o['note']}]" if o["note"] else ""))
    if len(occ) > a.limit:
        print(f"  ... {len(occ) - a.limit} more (--limit)")
    for f in audit.findings:
        print(f"{a.file}:{f['line']} [{f['severity']}] {f['rule']}: {f['message']}")
    print(f"{len(audit.events)} events, {len(occ)} occurrences, {errors} errors, {len(audit.findings) - errors} warnings")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
