#!/usr/bin/env python3
"""Audit a sudoers file for privilege-escalation traps that a line-by-line read misses.

Usage: python3 scripts/sudoers_audit.py [sudoers-file] [--json]
       python3 scripts/sudoers_audit.py --self-test

Reads a sudoers file (default /etc/sudoers) and reports, per rule:
  - LAST-MATCH WINS: a restrictive rule that is overridden because a broader
    later rule for the same user also matches. sudoers does NOT union; the
    LAST matching rule applies, so order is security.
  - NOPASSWD rules, escalated further when the command allows shell escape
    (editors, pagers, find, vim, less, awk, perl, python, tar, zip, env, setenv)
  - SETENV: with SETENV the user may set any env var for the command; combined
    with an interpreter or env-respecting binary this is a root shell.
  -Wildcard commands (ALL, /usr/bin/*, /bin/*) and wildcard-in-path traps
    (a `*` in a path matches spaces: "/usr/bin/*" also matches "/usr/bin/ssh
    attacker@host").
  - Runas rules granting ALL users / ALL commands (root-equivalent).
No sudo, no sudoers plugin: the file is parsed from text.

Expected values in --self-test are taken from sudoers(5) semantics, not from
running this script.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, asdict
from pathlib import Path

# commands that can spawn a shell or run arbitrary code even when the rule
# restricts arguments. Sudo's own documentation warns about exactly these.
ESCAPABLE = {
    "less", "more", "vim", "vi", "nano", "emacs", "view", "ed", "man", "awk",
    "gawk", "perl", "python", "python3", "ruby", "php", "lua", "find", "xargs",
    "tar", "zip", "unzip", "gzip", "cp", "mv", "ln", "dd", "install", "env",
    "setenv", "bash", "sh", "zsh", "dash", "ksh", "su", "script", "tcpdump",
    "nmap", "git", "strace", "gdb", "node", "docker", "podman",
}
# a command token is "path [args...]" — only the path is compared against ESCAPABLE
_CMD_SPLIT = re.compile(r'^("[^"]*"|\S+)\s*(.*)$')

ALIAS_DEF = re.compile(
    r"^(Cmnd_Alias|User_Alias|Host_Alias|Runas_Alias)\s+([A-Z][A-Z0-9_]*)\s*=\s*(.+)$"
)
DEFAULTS = re.compile(r"^Defaults\S*\s")
INCLUDE = re.compile(r"^@include\s+(\S+)|^#include\s+(\S+)")


@dataclass
class Rule:
    raw: str
    line: int
    users: list[str]
    hosts: list[str]
    runas: str  # "" = (root) implicit
    nopasswd: bool
    setenv: bool
    commands: list[str]
    problems: list[str]


def _split_top(s: str) -> list[str]:
    """split on whitespace that is outside quotes or parentheses (sudoers args)."""
    out, buf, q, depth = [], [], None, 0
    for ch in s:
        if q:
            buf.append(ch)
            if ch == q:
                q = None
        elif ch in "\"'":
            q = ch
            buf.append(ch)
        elif ch == "(":
            depth += 1
            buf.append(ch)
        elif ch == ")":
            depth -= 1
            buf.append(ch)
        elif ch.isspace() and depth == 0:
            if buf:
                out.append("".join(buf))
                buf = []
        else:
            buf.append(ch)
    if buf:
        out.append("".join(buf))
    return out


def parse_line(line: str) -> Rule | None:
    """Parse a user-specification line. Returns None for Defaults/Alias/#include/comments."""
    s = line.strip()
    if not s or s.startswith("#") or s.startswith("@") and "include" in s:
        return None
    if DEFAULTS.match(s) or ALIAS_DEF.match(s) or INCLUDE.match(s):
        return None
    # a continuation line (starts with a token that is not a user list) -> skip
    toks = _split_top(s)
    if len(toks) < 2:
        return None
    users = toks[0].split(",")
    hosts = toks[1].split(",")
    rest = " ".join(toks[2:])
    runas, nopasswd, setenv = "", False, False
    # leading tag block: (runas) and TAG: tokens, up to the first command
    while True:
        m = re.match(r'^\s*(\([^)]*\)|[A-Z_]+:)\s*(.*)$', rest)
        if not m:
            break
        tag, rest = m.group(1), m.group(2)
        if tag.startswith("("):
            runas = tag.strip("()")
        elif tag == "NOPASSWD:":
            nopasswd = True
        elif tag == "SETENV:":
            setenv = True
        # PASSWD:/NOEXEC:/LOG_INPUT:... are recorded by sudo, not security-relevant here
    # the command list is comma separated; each entry is "path [args...]"
    cmds = [c.strip() for c in re.split(r",(?![^(]*\))", rest) if c.strip()]
    if not cmds:
        return None
    return Rule(s, 0, users, hosts, runas, nopasswd, setenv, cmds, [])


def expand(alias_map: dict[str, list[str]], names: list[str]) -> list[str]:
    out = []
    for n in names:
        if n in alias_map:
            out += expand(alias_map, alias_map[n])
        else:
            out.append(n)
    return out


def analyse(text: str) -> list[Rule]:
    aliases: dict[str, list[str]] = {}
    rules: list[Rule] = []
    for n, line in enumerate(text.splitlines(), 1):
        m = ALIAS_DEF.match(line.strip())
        if m:
            aliases[m.group(2)] = [x.strip() for x in m.group(3).split(",")]
            continue
        r = parse_line(line)
        if r:
            r.line = n
            r.users = expand(aliases, r.users)
            r.hosts = expand(aliases, r.hosts)
            r.commands = expand(aliases, r.commands)
            rules.append(r)

    for r in rules:
        for c in r.commands:
            if c == "ALL":
                r.problems.append("ALL commands: root-equivalent")
                continue
            m = _CMD_SPLIT.match(c)
            path = (m.group(1) if m else c).strip('"')
            args = m.group(2) if m else ""
            base = path.rsplit("/", 1)[-1]
            if "*" in path:
                r.problems.append(f"wildcard path {path}: * matches spaces, so arguments can be smuggled")
            if base in ESCAPABLE:
                why = "shell-escapable command"
                if r.setenv:
                    why += " + SETENV: user-controlled env -> root shell"
                r.problems.append(f"{why}: {path}")
            if base == "sudoedit":
                r.problems.append("sudoedit: editor -> shell escape unless NOEXEC")
        if r.runas and (r.runas.upper() == "ALL" or "ALL" in r.runas.split(",")):
            r.problems.append("(ALL) runas: any user")
        if r.nopasswd:
            r.problems.append("NOPASSWD")

    # LAST MATCH WINS: a later rule for the same user+host overrides an earlier one.
    for i, a in enumerate(rules):
        for b in rules[i + 1:]:
            if set(a.users) & set(b.users) and set(a.hosts) & set(b.hosts):
                a.problems.append(f"overridden by line {b.line} (last matching rule wins)")
                break
    return rules


def report(rules: list[Rule], path: str) -> int:
    print(f"{path}: {len(rules)} rule(s)")
    flagged = 0
    for r in rules:
        if r.problems:
            flagged += 1
            print(f"  L{r.line} {','.join(r.users)} -> {', '.join(r.commands)[:60]}")
            for p in r.problems:
                print(f"      {p}")
    print(f"{flagged} rule(s) flagged")
    return 1 if flagged else 0


def self_test() -> int:
    sample = """# sudoers
Defaults env_reset
Cmnd_Alias ADMIN = /usr/bin/systemctl, /usr/bin/journalctl
alice ALL=(ALL) NOPASSWD: ALL
bob ALL=(root) /usr/bin/vim /etc/hosts
carol ALL=(root) NOPASSWD: SETENV: /usr/bin/python3 /opt/x.py
dan ALL=(root) /usr/bin/systemctl restart app
dan ALL=(root) ALL
"""
    rules = analyse(sample)
    by = {r.users[0]: r for r in rules}
    assert "ALL commands: root-equivalent" in by["alice"].problems
    assert "NOPASSWD" in by["alice"].problems
    vim = by["bob"].problems
    assert any("shell-escapable" in p and "/usr/bin/vim" in p for p in vim), vim
    carol = by["carol"].problems
    assert any("SETENV" in p for p in carol), carol  # SETENV + python = root shell
    dan_rules = [r for r in rules if r.users == ["dan"]]
    assert len(dan_rules) == 2
    # sudoers(5): the LAST matching rule applies, so the restricted restart rule is dead
    assert any("overridden by line" in p for p in dan_rules[0].problems), dan_rules[0].problems
    assert not dan_rules[1].problems or "overridden" not in " ".join(dan_rules[1].problems)
    # wildcard smuggle
    w = analyse("eve ALL=(root) /usr/bin/*\n")
    assert any("wildcard" in p for p in w[0].problems), w[0].problems
    # alias expansion into commands: one entry = path + args, kept together
    a = analyse("Cmnd_Alias A = /usr/bin/less /var/log/*\nf ALL=(root) A\n")
    assert a[0].commands == ["/usr/bin/less /var/log/*"], a[0].commands
    assert any("/usr/bin/less" in p for p in a[0].problems), a[0].problems  # shell-escapable
    # malformed: unterminated quote does not crash
    analyse('g ALL=(root) "/usr/bin/less /var/log/x\n')
    # missing file goes through main(): one error line, exit 2
    import contextlib, io
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = main(["/nonexistent/sudoers"])
    assert rc == 2 and buf.getvalue().startswith("error: /nonexistent/sudoers:"), (rc, buf.getvalue())
    print("self-test ok")
    return 0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("path", nargs="?", default="/etc/sudoers")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(argv)
    if a.self_test:
        return self_test()
    try:
        text = Path(a.path).read_text(encoding="utf-8")
    except OSError as e:
        print(f"error: {a.path}: {e.strerror or e}")
        return 2
    rules = analyse(text)
    if a.json:
        print(json.dumps([asdict(r) for r in rules], indent=2))
        return 1 if any(r.problems for r in rules) else 0
    return report(rules, a.path)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
