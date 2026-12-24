#!/usr/bin/env python3
"""Rebuild auditd events from raw audit.log records: one line per event, arguments decoded.

Usage: audit_events.py [--auid N|unset] [--key KEY] [--flagged] [--passwd FILE] [--json] LOG [LOG ...]

Give all rotated files together: one event may be split over two of them.
Exit: 0 events printed (or none matched), 2 unreadable input or no audit records in it.
"""
from __future__ import annotations

import argparse
import json
import re
import shlex
import sys
from datetime import datetime, timezone

HEAD = re.compile(r"(?:node=(\S+) )?type=(\S+) msg=audit\((\d+)\.(\d+):(\d+)\) ?: ?(.*)")
FIELD = re.compile(r"""([A-Za-z_][\w-]*(?:\[\d+\])?)=("[^"]*"|\(null\)|[^\s"']*)""")
ARG = re.compile(r"a(\d+)(?:\[(\d+)\])?$")
UNSET = "4294967295"    # (uid_t)-1: no login session, e.g. a daemon
VOLATILE = ("/tmp/", "/var/tmp/", "/dev/shm/", "/run/shm/", "/memfd:")
INTERPRETER = re.compile(r"/(ba|da|z|k)?sh$|/(python|perl|ruby|php|node)[\d.]*$")


def to_bytes(raw: str) -> bytes:
    """Value of a string field. The kernel quotes plain text and writes anything else as hex."""
    if raw.startswith('"'):
        return raw[1:-1].encode("utf-8", "surrogateescape")
    if re.fullmatch(r"(?:[0-9A-Fa-f]{2})+", raw):
        return bytes.fromhex(raw)
    return b"" if raw == "(null)" else raw.encode("utf-8", "surrogateescape")


def text(raw: str) -> str:
    return to_bytes(raw).decode("utf-8", "backslashreplace")


def shown(arg: str) -> str:
    """Shell-quoted, with control characters escaped so that a log line cannot be forged."""
    if arg.isprintable():
        return shlex.quote(arg)
    out = "".join("\\'" if c == "'" else c if c.isprintable() and c != "\\" else
                  c.encode("unicode_escape").decode() for c in arg)
    return f"$'{out}'"


def parse_line(line: str):
    m = HEAD.match(line.strip("\r\n"))
    if not m:
        return None
    node, rtype, sec, ms, serial, rest = m.groups()
    # user-space records keep their fields inside msg='...'
    rest = re.sub(r"\bmsg='(.*)'", r"\1", rest)
    return (node or "", int(sec), ms, int(serial)), rtype, dict(FIELD.findall(rest))


def execve_args(records: list[dict]) -> tuple[list[str], bool]:
    """argv from all EXECVE records of one event, and whether part of it is missing."""
    pieces: dict[int, dict[int, str]] = {}
    want: dict[int, int] = {}
    argc = 0
    for r in records:
        argc = max(argc, int(r["argc"]) if r.get("argc", "").isdigit() else 0)
        for k, v in r.items():
            m = ARG.match(k)
            if m:
                pieces.setdefault(int(m[1]), {})[int(m[2] or 0)] = v
            elif re.fullmatch(r"a\d+_len", k) and v.isdigit():
                want[int(k[1:-4])] = int(v)
    # argc comes from the log, so do not allocate by it
    missing = len(pieces) < argc
    args = []
    for i in sorted(pieces):
        parts = [pieces[i][j] for j in sorted(pieces[i])]
        # aN_len counts characters as logged: hex digits when the value is hex
        if sum(len(p.strip('"')) for p in parts) < want.get(i, 0) or max(pieces[i]) + 1 != len(parts):
            missing = True
        args.append(b"".join(map(to_bytes, parts)).decode("utf-8", "backslashreplace"))
    return args, missing


def build(key: tuple, recs: list[tuple[str, dict]], names: dict[str, str]) -> dict:
    node, sec, ms, serial = key
    by: dict[str, list[dict]] = {}
    for t, f in recs:
        by.setdefault(t, []).append(f)
    main_type = "SYSCALL" if "SYSCALL" in by else recs[0][0]
    f = by[main_type][0]

    def user(field):
        n = f.get(field)
        if n is None:
            return None
        if n in (UNSET, "-1"):
            return "unset"
        name = f.get(field.upper(), "").strip('"') or names.get(n, "")
        return f"{name}({n})" if name and name != "unknown" else n

    cwd = text(next((r["cwd"] for r in by.get("CWD", []) + [f] if "cwd" in r), ""))
    paths = []
    for p in by.get("PATH", []):
        name = text(p.get("name", ""))
        if name and not name.startswith("/") and cwd:
            name = cwd.rstrip("/") + "/" + re.sub(r"^(\./)+", "", name)
        paths.append((p.get("nametype", ""), name, p.get("item", "")))
    args, missing = execve_args(by.get("EXECVE", []))
    exe = text(f.get("exe", ""))
    keys = [k for k in text(f.get("key", "")).split("\x01") if k]

    source, command = "", ""
    if args:
        source, command = "execve", " ".join(map(shown, args))
    elif "cmd" in f:
        cmd = text(f["cmd"])    # one string, sudo does not log where an argument ends
        source, command = "sudo", cmd if cmd.isprintable() else shown(cmd)
    elif "PROCTITLE" in by:
        title = text(by["PROCTITLE"][0].get("proctitle", ""))
        source, command = "proctitle", " ".join(shown(a) for a in title.rstrip("\0").split("\0"))

    auid, euid = f.get("auid"), f.get("euid", f.get("uid"))
    flags = []
    if auid not in (None, UNSET, "-1", "0") and euid == "0" and main_type == "SYSCALL":
        flags.append("as-root")
    if args:
        started = [exe] + [n for _, n, item in paths if item == "0"]
        if INTERPRETER.search(exe):
            started += args[1:2]
        if any(s.startswith(VOLATILE) for s in started):
            flags.append("tmp-exec")
    if main_type in ("DAEMON_END", "DAEMON_ABORT") or main_type == "CONFIG_CHANGE" and (
            f.get("op") == "remove_rule" or f.get("audit_enabled") == "0" or auid not in (None, UNSET, "-1")):
        flags.append("audit-change")
    if missing:
        flags.append("incomplete")

    ok = f.get("success", f.get("res", ""))
    return {
        "time": datetime.fromtimestamp(sec, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.") + ms + "Z",
        "serial": serial, "node": node, "type": main_type,
        "auid": user("auid"), "uid": user("uid"), "euid": user("euid"), "session": f.get("ses"),
        "result": {"yes": "ok", "1": "ok", "success": "ok", "no": "FAILED", "0": "FAILED", "failed": "FAILED"}.get(ok, ""),
        "exit": f.get("exit"), "exe": exe, "cwd": cwd, "keys": keys,
        "command": command, "command_source": source,
        "paths": [{"nametype": t, "path": n} for t, n, _ in paths],
        "detail": {k: f[k] for k in ("op", "audit_enabled", "old", "acct", "addr") if k in f},
        "flags": flags, "_auid": auid,
    }


def load(lines, names=None) -> list[dict]:
    # Records of parallel events are interleaved and the serial restarts at boot,
    # so the event id is (node, time, serial), never the serial or the line order.
    groups: dict[tuple, list] = {}
    for line in lines:
        got = parse_line(line)
        if got:
            groups.setdefault(got[0], []).append(got[1:])
    order = sorted(groups, key=lambda k: (k[1], k[2], k[3], k[0]))
    return [build(k, groups[k], names or {}) for k in order]


def render(e: dict) -> str:
    who = e["auid"] or "?"
    acts = e["euid"] or e["uid"]
    if acts and acts != who:
        who += " as " + acts
    out = [e["time"], f"#{e['serial']}"] + ([e["node"]] if e["node"] else []) + [e["type"], who]
    if e["result"]:
        out.append(e["result"] + (f"({e['exit']})" if e["result"] == "FAILED" and e["exit"] else ""))
    out += [f"[{x}]" for x in e["flags"]]
    if e["keys"]:
        out.append("key=" + ",".join(map(shown, e["keys"])))
    line = " ".join(out)
    if e["command"]:
        line += f"\n    {e['command_source']}: {e['command']}" + (f"  (in {shown(e['cwd'])})" if e["cwd"] else "")
    if e["command_source"] != "execve":
        line += "".join(f"\n    {p['nametype'].lower()}: {shown(p['path'])}" for p in e["paths"] if p["nametype"] != "PARENT")
    if e["detail"]:
        line += "\n    " + " ".join(f"{k}={shown(text(v)) if k == 'acct' else v}" for k, v in e["detail"].items())
    return line


def self_test() -> int:
    # Record quoted in the Red Hat Enterprise Linux Security Guide, "Understanding Audit log
    # files"; the guide gives the decoded command as `cat /etc/ssh/sshd_config`, exit -13 = EACCES.
    rh = """type=SYSCALL msg=audit(1364481363.243:24287): arch=c000003e syscall=2 success=no exit=-13 a0=7fffd19c5592 a1=0 a2=7fffd19c4b50 a3=a items=1 ppid=2686 pid=3538 auid=1000 uid=1000 gid=1000 euid=1000 suid=1000 fsuid=1000 egid=1000 sgid=1000 fsgid=1000 tty=pts0 ses=1 comm="cat" exe="/bin/cat" key="sshd_config"
type=CWD msg=audit(1364481363.243:24287):  cwd="/home/shadowman"
type=PATH msg=audit(1364481363.243:24287): item=0 name="/etc/ssh/sshd_config" inode=409248 dev=fd:00 mode=0100600 ouid=0 ogid=0 rdev=00:00 nametype=NORMAL
type=PROCTITLE msg=audit(1364481363.243:24287) : proctitle=636174002F6574632F7373682F737368645F636F6E666967"""
    e, = load(rh.splitlines())
    assert e["command"] == "cat /etc/ssh/sshd_config" and e["exit"] == "-13" and e["result"] == "FAILED"
    # `date -ud @1364481363` -> 2013-03-28 14:36:03
    assert e["time"] == "2013-03-28T14:36:03.243Z" and e["keys"] == ["sshd_config"] and e["flags"] == []

    # Hex below converted by hand from the ASCII table: 69 64 = "id", 61 20 62 = "a b", 6C 73 = "ls".
    def ev(body, t="EXECVE", ts="1000.001:7"):
        return f"type={t} msg=audit({ts}): {body}"
    def one(*lines):
        got, = load(lines)
        return got
    # quoted "6964" is the text 6964; bare 6964 is hex for id
    assert one(ev('argc=3 a0="6964" a1=6964 a2=612062'))["command"] == "6964 id 'a b'"
    # kernel/auditsc.c audit_log_execve_info(): " a%d_len=%lu" then " a%d[%d]=", over several records;
    # C3 A9 is one UTF-8 letter (U+00E9), cut between two chunks
    split = one(ev('argc=2 a0="sh" a1_len=8 a1[0]=61C3'), ev("a1[1]=A962"))
    assert split["command"] == "sh 'a\u00e9b'" and split["flags"] == []
    assert one(ev('argc=2 a0="sh" a1_len=8 a1[0]=61C3'))["flags"] == ["incomplete"]
    assert one(ev('argc=3 a0="ls"'))["flags"] == ["incomplete"]
    # an argument with a newline (0A) stays on one line
    assert one(ev('argc=2 a0="ls" a1=610A62'))["command"] == "ls $'a\\nb'"
    # interleaved events; same serial at another time (after a reboot) is another event
    mixed = load([ev('argc=1 a0="a"'), ev('argc=1 a0="b"', ts="1000.001:8"), ev('cwd="/x"', "CWD"),
                  ev('argc=1 a0="c"', ts="2000.001:7")])
    assert [(x["command"], x["cwd"]) for x in mixed] == [("a", "/x"), ("b", ""), ("c", "")]
    sysc = 'success=yes exit=0 auid=%s uid=0 euid=0 ses=1 exe="%s" key=%s'
    args = ev('argc=2 a0="bash" a1="/tmp/x"')
    # login user acting as root; script in /tmp run by an interpreter; two keys joined by 01 ("a", "b")
    e = one(ev(sysc % (1001, "/usr/bin/bash", "610162"), "SYSCALL"), args)
    assert e["flags"] == ["as-root", "tmp-exec"] and e["keys"] == ["a", "b"]
    e = one(ev(sysc % (UNSET, "/usr/bin/cat", "(null)"), "SYSCALL"), args)
    assert e["flags"] == [] and e["auid"] == "unset" and e["keys"] == []
    # enriched format: names after 0x1D; they beat a passwd file
    line = ev(sysc % (1001, "/bin/ls", "(null)") + '\x1dAUID="alice" UID="root"', "SYSCALL")
    assert load([line], {"1001": "bob"})[0]["auid"] == "alice(1001)"
    # relative PATH names are relative to the CWD record
    e = one(ev(sysc % (1001, "/bin/rm", "(null)"), "SYSCALL"), ev('cwd="/etc"', "CWD"),
            ev('item=1 name="./shadow" nametype=DELETE', "PATH"))
    assert e["paths"] == [{"nametype": "DELETE", "path": "/etc/shadow"}]
    # user-space record: fields inside msg='...'
    e = one(ev("pid=1 uid=1001 auid=1001 ses=1 msg='cwd=\"/\" cmd=6C73202D6C exe=\"/usr/bin/sudo\" res=success'", "USER_CMD"))
    assert e["command"] == "ls -l" and e["command_source"] == "sudo" and e["result"] == "ok"
    assert one(ev("op=set audit_enabled=0 old=1 auid=1001 ses=3 res=1", "CONFIG_CHANGE"))["flags"] == ["audit-change"]
    assert one(ev(f"op=set audit_backlog_limit=8192 old=64 auid={UNSET} ses={UNSET} res=1", "CONFIG_CHANGE"))["flags"] == []
    # malformed: no header, cut line, odd hex, empty
    assert load(["", "garbage", "type=SYSCALL msg=audit(12"]) == []
    assert one(ev('argc=99999999999 a0=696 a1="un'))["flags"] == ["incomplete"]
    print("self-test ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("logs", nargs="*", metavar="LOG")
    ap.add_argument("--auid", help="only this login uid (a number, or 'unset')")
    ap.add_argument("--key", help="only events with this rule key")
    ap.add_argument("--flagged", action="store_true", help="only events with a [flag]")
    ap.add_argument("--passwd", help="passwd file copied from the audited host, for user names")
    ap.add_argument("--json", action="store_true", help="one JSON object per line")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if not a.logs:
        ap.error("give at least one audit log")
    lines, names = [], {}
    for path in ([a.passwd] if a.passwd else []) + a.logs:
        try:
            with open(path, encoding="utf-8", errors="surrogateescape", newline="\n") as fh:
                got = fh.readlines()
        except OSError as exc:
            print(f"error: {path}: {exc.strerror}", file=sys.stderr)
            return 2
        if path == a.passwd:
            names = {p[2]: p[0] for p in (x.split(":") for x in got) if len(p) > 3}
        elif not any(HEAD.match(x) for x in got):
            print(f"error: {path}: no audit records (expected lines with type=... msg=audit(...))", file=sys.stderr)
            return 2
        else:
            lines += got
    events = load(lines, names)
    want = UNSET if a.auid == "unset" else a.auid
    hits = [e for e in events if (not want or e["_auid"] == want) and (not a.key or a.key in e["keys"])
            and (not a.flagged or e["flags"])]
    for e in hits:
        e.pop("_auid")
        print(json.dumps(e) if a.json else render(e))
    if not a.json:
        print(f"{len(hits)} of {len(events)} events")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
