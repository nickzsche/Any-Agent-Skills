#!/usr/bin/env python3
"""Audit logrotate config for entries that are skipped, never fire or lose lines.

Usage: logrotate_audit.py [--root DIR] [--runs daily|hourly] [--json] CONFIG [CONFIG ...]

Configs are read in the given order and global options carry over, as in logrotate.
--root DIR is put in front of absolute `include` paths (to audit a copied /etc).
Exit: 0 no high finding, 1 high finding(s), 2 unreadable input.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import shlex
import sys
import tempfile

TIMES = {"hourly", "daily", "weekly", "monthly", "yearly"}
SCRIPTS = {"prerotate", "postrotate", "firstaction", "lastaction", "preremove"}
COUNTS = {"rotate", "maxage", "minage", "start", "shredcycles"}
SIZES = {"size", "minsize", "maxsize"}
NEGATABLE = {"compress", "copy", "copytruncate", "create", "createolddir", "dateext",
             "delaycompress", "mail", "missingok", "olddir", "renamecopy",
             "sharedscripts", "shred", "allowhardlink"}
KNOWN = (TIMES | COUNTS | SIZES | NEGATABLE | {"no" + n for n in NEGATABLE} | {
    "addextension", "compresscmd", "compressext", "compressoptions", "dateformat",
    "datehourago", "dateyesterday", "errors", "extension", "ifempty", "notifempty",
    "ignoreduplicates", "include", "maillast", "mailfirst", "su", "tabooext", "taboopat",
    "uncompresscmd"})
# man logrotate, "tabooext": files with these endings in an included directory are ignored
TABOO = (",v", ".cfsaved", ".disabled", ".dpkg-bak", ".dpkg-del", ".dpkg-dist", ".dpkg-new",
         ".dpkg-old", ".rpmnew", ".rpmorig", ".rpmsave", ".swp", ".ucf-dist", ".ucf-new",
         ".ucf-old", "~")
GLOB = re.compile(r"[*?\[]")


def bad_value(key: str, val: str) -> bool:
    if key == "rotate":
        return not re.fullmatch(r"-1|\d+", val)
    if key in COUNTS:
        return not re.fullmatch(r"\d+", val)
    if key in SIZES:
        return not re.fullmatch(r"\d+[kKMG]?", val)
    return key == "weekly" and bool(val) and not re.fullmatch(r"[0-7]", val)


def sample_names(pattern: str) -> list[str]:
    """File names the glob matches: `*` as nothing and `*` as "app" (a glob skips dot files)."""
    def one(m):
        tok = m.group(0)
        return next((c for c in "a0z.-_" if fnmatch.fnmatchcase(c, tok)), "a")
    base = re.sub(r"\[[^\]]+\]|\?", one, os.path.basename(pattern))
    return [s for s in (base.replace("*", ""), base.replace("*", "app")) if s and s[0] != "."]


def rotated_name(name: str, opts: dict, compressed: bool) -> str:
    stamp = "-20250101" if opts.get("dateext") else ".1"
    ext = opts.get("extension") or ""
    if ext and name.endswith(ext):
        name = name[: -len(ext)] + stamp + ext
    else:
        name += stamp + ext
    return name + (opts.get("compressext") or ".gz" if compressed else "")


class Audit:
    def __init__(self, root: str = "", runs: str = "daily"):
        self.root, self.runs = root, runs
        self.globals: dict = {}
        self.findings: list[dict] = []
        self.entries: list[dict] = []
        self.active: set[str] = set()

    def add(self, sev, rule, path, line, msg):
        self.findings.append({"severity": sev, "rule": rule, "file": path, "line": line, "message": msg})

    # -- reading ---------------------------------------------------------------
    def read(self, path: str, dropin: bool = False) -> None:
        if os.path.isdir(path):
            for name in sorted(os.listdir(path)):
                full = os.path.join(path, name)
                if os.path.isfile(full) and not name.endswith(TABOO):
                    self.read(full, True)
            return
        real = os.path.realpath(path)
        if real in self.active:
            return
        self.active.add(real)
        with open(path, encoding="utf-8", errors="replace") as fh:
            self.parse(fh.read(), path, dropin)
        self.active.discard(real)

    def parse(self, text: str, path: str, dropin: bool = False) -> None:
        patterns: list[str] = []
        head = 0            # line of the first pattern of the entry
        entry: dict | None = None
        script = None       # (keyword, line) while inside a script body
        seen: dict = {}     # criterion set so far in this scope
        gseen: dict = {}
        for n, raw in enumerate(text.splitlines(), 1):
            line = raw.strip()
            if script:
                if line.split()[:1] == ["endscript"]:
                    script = None
                continue
            if not line or line.startswith("#"):
                continue
            if entry is None and line[0] in "/\"'~{":
                before, brace, line = line.partition("{")
                head = head or n
                try:
                    patterns += shlex.split(before)
                except ValueError:
                    self.add("high", "bad-value", path, n, "unbalanced quote in the log file name")
                if not brace:
                    continue
                entry = {"file": path, "line": head, "patterns": patterns, "opts": dict(self.globals)}
                patterns, head, seen = [], 0, {}
                line = line.strip()
                if not line:
                    continue
            if entry is not None and line.startswith("}"):
                self.entries.append(entry)
                entry = None
                continue
            m = re.match(r"([^\s=]+)[\s=]*(.*)", line)
            if not m:
                self.add("medium", "unknown-directive", path, n, f"'{line}' is not a directive; logrotate ignores the line")
                continue
            key, val = m.groups()
            if key in SCRIPTS:
                script = (key, n)
                if entry is not None:
                    entry["opts"][key] = True
                continue
            if key == "include":
                self.include(val, path, n)
                continue
            self.directive(key, val, path, n, entry, seen if entry else gseen, dropin)
        if script:
            self.add("high", "missing-endscript", path, script[1],
                     f"{script[0]} has no endscript line; this entry and every entry below it in the file are dropped")
        elif entry is not None:
            self.entries.append(entry)

    def include(self, val: str, path: str, n: int) -> None:
        target = val
        if self.root and val.startswith("/"):
            target = os.path.join(self.root, val.lstrip("/"))
        try:
            self.read(target)
        except OSError as exc:
            self.add("high", "include-unreadable", path, n, f"include {val}: {exc.strerror}; none of its entries are loaded")

    def directive(self, key, val, path, n, entry, seen, dropin) -> None:
        opts = entry["opts"] if entry else self.globals
        if key not in KNOWN:
            self.add("medium", "unknown-directive", path, n, f"'{key}' is not a directive; logrotate ignores the line")
            return
        if dropin and entry is None and key not in ("tabooext", "taboopat"):
            self.add("medium", "global-leak", path, n,
                     f"'{key}' is outside any {{ }} in a drop-in; it changes the defaults of every entry read after it, other files included")
        if key in COUNTS | SIZES and not val:
            self.add("high", "bad-value", path, n, f"{key} has no value")
            return
        if bad_value(key, val):
            why = "a comment must be on its own line" if "#" in val else \
                "units are k, M or G, whole numbers only" if key in SIZES else "not a valid number"
            scope = "this entry and every entry below it in the file are dropped" if key == "weekly" else \
                "the whole entry is skipped" if entry else "the file is rejected"
            self.add("high", "bad-value", path, n, f"{key} '{val}': {why}; {scope}")
            opts.setdefault(key, None)
            if key == "rotate":
                opts["rotate"] = "?"     # do not also report "no rotate count"
            return
        if key in TIMES or key == "size":
            prev = seen.get("criterion")
            if prev and (prev == "size") != (key == "size"):
                self.add("high", "criterion-override", path, n,
                         f"'{key}' cancels '{prev}' from line {seen['line']}; the last one wins, they do not combine"
                         " (minsize = time AND size, maxsize = time OR size)")
            seen.update(criterion=key, line=n)
            opts["criterion"] = key
        elif key.startswith("no") and key[2:] in NEGATABLE:
            opts[key[2:]] = None
        else:
            opts[key] = val or True

    # -- checks on complete entries --------------------------------------------
    def check(self) -> list[dict]:
        for i, e in enumerate(self.entries):
            self.check_entry(e)
            self.check_duplicate(e, self.entries[:i])
        order = {"high": 0, "medium": 1, "low": 2}
        self.findings.sort(key=lambda f: (f["file"], f["line"], order[f["severity"]], f["rule"]))
        return self.findings

    def check_entry(self, e: dict) -> None:
        o = e["opts"]

        def add(sev, rule, msg):
            self.add(sev, rule, e["file"], e["line"], msg)

        if o.get("rotate") is None:
            add("high", "no-rotate-count", "no rotate count here or in the globals read before it; the default is 0, so the log is deleted at rotation")
        if not (o.get("copytruncate") or o.get("copy") or any(o.get(s) for s in SCRIPTS - {"preremove"})):
            gz = "; compress without delaycompress then deletes that file, and those lines with it" \
                if o.get("compress") and not o.get("delaycompress") else ""
            add("medium", "writer-not-told", "no postrotate and no copytruncate: a program that keeps the log open goes on writing to the renamed file" + gz)
        for p in e["patterns"]:
            if not GLOB.search(p) or o.get("olddir"):
                continue
            packed = [False, True] if o.get("delaycompress") else [bool(o.get("compress"))]
            hit = next((r for s in sample_names(p) for c in packed
                        if fnmatch.fnmatchcase(r := rotated_name(s, o, c), os.path.basename(p))), None)
            if hit:
                add("high", "rotates-own-output", f"{p} also matches the rotated file {hit}; it is rotated again on every run and never expires")
        many = len(e["patterns"]) > 1 or any(GLOB.search(p) for p in e["patterns"])
        if many and o.get("postrotate") and not o.get("sharedscripts"):
            add("low", "script-per-file", "postrotate runs once per rotated file; add sharedscripts to signal the program once")
        if o.get("delaycompress") and not o.get("compress"):
            add("low", "no-effect", "delaycompress does nothing without compress")
        crit = o.get("criterion")
        if self.runs == "daily":
            if crit == "hourly":
                add("high", "runs-too-rarely", "hourly, but logrotate itself runs once a day; change logrotate.timer or cron too")
            elif crit == "size" or o.get("maxsize"):
                add("low", "size-checked-daily", "size limits are tested only when logrotate runs (once a day); the log can grow far past them in between")
        else:
            fmt = o.get("dateformat")
            fine = re.search(r"%[Hs]", fmt) if isinstance(fmt, str) else crit == "hourly"
            if o.get("dateext") and not fine and (crit in ("size", "hourly") or o.get("maxsize")):
                add("high", "dateext-collision", "a second rotation on the same day has the same dateext name; logrotate reports \"already exists\" and skips it. Use dateformat -%Y%m%d-%s")

    def check_duplicate(self, e: dict, earlier: list[dict]) -> None:
        for p in e["patterns"]:
            for old in earlier:
                for q in old["patterns"]:
                    same_dir = os.path.dirname(p) == os.path.dirname(q)
                    if p != q and not (same_dir and (fnmatch.fnmatchcase(p, q) or fnmatch.fnmatchcase(q, p))):
                        continue
                    if old["opts"].get("ignoreduplicates"):
                        continue
                    self.add("high", "duplicate-entry", e["file"], e["line"],
                             f"{p} overlaps {q} ({old['file']}:{old['line']}); the first entry read wins, and this one stops at the shared file")
                    return


def self_test() -> int:
    # Every expected result below was observed on logrotate 3.21.0 with small log files,
    # or is stated in logrotate(8); the message or the man section is quoted.
    def run(text, runs="daily", dropin=False):
        a = Audit(runs=runs)
        a.parse(text, "t", dropin)
        return {(f["rule"], f["line"]) for f in a.check()}, a

    def rules(text, **kw):
        return {r for r, _ in run(text, **kw)[0]}

    ok = "/a/x.log {\n rotate 3\n weekly\n copytruncate\n}\n"
    assert rules(ok) == set()
    # "bad rotation count '3 # keep'" / "found error in /a/x.log , skipping"
    assert ("bad-value", 2) in run("/a/x.log {\n rotate 3 # keep\n copy\n}\n")[0]
    # "bad weekly directive ' # x'"; a trailing comment on a word without value is accepted
    assert "bad-value" in rules("/a/x.log {\n rotate 1\n copy\n weekly # x\n}\n")
    assert rules("/a/x.log {\n rotate 1\n copy\n daily # x\n}\n") == set()
    # accepted: 100, 1k, 1K, 10M, =10M ; refused: "unknown unit 'm'", '1MB', '1.5M', '10 M', '-5', '1T'
    for good in ("100", "1k", "1K", "10M", "=10M"):
        assert "bad-value" not in rules(f"/a/x {{\n rotate 1\n size {good}\n}}\n"), good
    for bad in ("1m", "1g", "1MB", "1.5M", "10 M", "-5", "1T", ""):
        assert "bad-value" in rules(f"/a/x {{\n rotate 1\n size {bad}\n}}\n"), bad
    assert not bad_value("rotate", "-1") and bad_value("rotate", "-2")
    # "note: 'daily' overrides previously specified 'size'"; a local size over a global weekly is normal
    assert ("criterion-override", 3) in run("/a/x {\n size 1k\n daily\n rotate 3\n}\n")[0]
    assert "criterion-override" not in rules("weekly\n/a/x {\n size 1k\n rotate 3\n}\n")
    # no rotate: x.log was gone after one run. Globals apply only to entries below them.
    assert "no-rotate-count" in rules("/a/x {\n copy\n}\nrotate 5\n")
    assert "no-rotate-count" not in rules("rotate 5\n/a/x {\n copy\n}\n")
    # observed names: `*` -> x.log.1.1 ; `x.log*` + compress -> x.log.1.gz.1.gz ; *.log + extension .log -> x.1.1.log
    body = " {\n rotate 3\n copy\n %s\n}\n"
    for pat, opt in (("/a/*", "missingok"), ("/a/x.log*", "compress"), ("/a/*.log", "extension .log")):
        assert "rotates-own-output" in rules(pat + body % opt), pat
    for pat, opt in (("/a/*.log", "compress"), ("/a/*log", "missingok"), ("/a/*", "olddir old"), ("/a/x-[0-9].log", "dateext")):
        assert "rotates-own-output" not in rules(pat + body % opt), pat
    # "duplicate log entry for /a/x.log"; ignoreduplicates works on the FIRST entry only
    dup = "/a/x.log {\n rotate 1\n copy\n%s}\n/a/*.log {\n rotate 1\n copy\n%s}\n"
    assert ("duplicate-entry", 5) in run(dup % ("", ""))[0]
    assert "duplicate-entry" not in rules(dup % (" ignoreduplicates\n", ""))
    assert "duplicate-entry" in rules(dup % ("", " ignoreduplicates\n"))
    assert "duplicate-entry" not in rules(dup.replace("/a/*.log", "/a/b/*.log") % ("", ""))
    # "prerotate, postrotate or preremove without endscript"
    assert ("missing-endscript", 2) in run("/a/x {\n postrotate\n true\n}\n/a/y {\n}\n")[0]
    # braces and directives inside a script body are shell, not config
    assert rules("/a/x {\n rotate 1\n postrotate\n  if true; then { size 1m; }; fi\n endscript\n}\n") == set()
    # "destination x.log-20261225 already exists, skipping rotation"
    coll = "/a/x {\n rotate 1\n size 1\n copy\n dateext\n%s}\n"
    assert "dateext-collision" in rules(coll % "", runs="hourly")
    assert "dateext-collision" not in rules(coll % " dateformat -%Y%m%d-%s\n", runs="hourly")
    # logrotate(8), hourly: "usually logrotate is configured to be run by cron daily"
    assert "runs-too-rarely" in rules("/a/x {\n rotate 1\n hourly\n copy\n}\n")
    # hourly's default dateformat is -%Y%m%d%H, so no collision
    assert rules("/a/x {\n rotate 1\n hourly\n copy\n dateext\n}\n", runs="hourly") == set()
    # a global option in one drop-in changed the entry of the next one
    assert "global-leak" in rules("compress\n" + ok, dropin=True)
    # several names, brace on its own line, quoted name with a space
    a = run('"/a/my app.log"\n/a/y.log\n{\n rotate=5\n copy\n}\n')[1]
    assert a.entries[0]["patterns"] == ["/a/my app.log", "/a/y.log"] and a.entries[0]["opts"]["rotate"] == "5"
    # malformed / empty input must not crash
    assert rules("") == set()
    run("}\n{\n=\n/a/'x {\n")
    # include: --root, taboo endings, alphabetic order, missing target
    with tempfile.TemporaryDirectory() as tmp:
        d = os.path.join(tmp, "etc", "logrotate.d")
        os.makedirs(d)
        for name in ("b", "a", "c.dpkg-old"):
            with open(os.path.join(d, name), "w", encoding="utf-8") as fh:
                fh.write(f"/v/{name} {{\n rotate 1\n copy\n}}\n")
        a = Audit(root=tmp)
        a.parse("include /etc/logrotate.d\ninclude /etc/nope\n", "main")
        assert [e["patterns"] for e in a.entries] == [["/v/a"], ["/v/b"]]
        assert [(f["rule"], f["line"]) for f in a.check()] == [("include-unreadable", 2)]
    print("self-test ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("configs", nargs="*", metavar="CONFIG")
    ap.add_argument("--root", default="", help="prefix for absolute include paths")
    ap.add_argument("--runs", choices=("daily", "hourly"), default="daily", help="how often logrotate itself is started")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if not args.configs:
        ap.error("give at least one config file")
    audit = Audit(args.root, args.runs)
    for path in args.configs:
        try:
            audit.read(path)
        except OSError as exc:
            print(f"error: {path}: {exc.strerror}", file=sys.stderr)
            return 2
    found = audit.check()
    count = {s: sum(f["severity"] == s for f in found) for s in ("high", "medium", "low")}
    if args.json:
        print(json.dumps({"entries": len(audit.entries), "findings": found}, indent=2))
    else:
        for f in found:
            print(f"{f['file']}:{f['line']} [{f['severity']}] {f['rule']}: {f['message']}")
        print(f"{len(audit.entries)} entries, " + ", ".join(f"{v} {k}" for k, v in count.items()))
    return 1 if count["high"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
