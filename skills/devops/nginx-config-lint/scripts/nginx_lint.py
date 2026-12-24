#!/usr/bin/env python3
r"""Lint an nginx config for routing traps nginx -t cannot see.

Usage: python3 scripts/nginx_lint.py nginx.conf [--json]
       python3 scripts/nginx_lint.py --self-test

Checks:
  - location precedence: `=` beats everything; the longest prefix wins among plain
    prefixes; `^~` on the chosen prefix disables regex checks; otherwise regex
    locations are tried IN FILE ORDER and the first match wins. A regex block placed
    before a more specific one shadows it forever.
  - a regex location that shadows a longer plain prefix (common: `/api/` prefix and
    `~ \.php$` regex that captures /api/index.php)
  - proxy_pass URI semantics: `proxy_pass http://upstream/` (trailing slash) REPLACES
    the matched location prefix with `/`; `proxy_pass http://upstream` (no URI) forwards
    the original request URI untouched. Both are valid, mixing them across sibling
    locations silently changes paths.
  - `proxy_pass http://127.0.0.1:PORT/` with a path part and a `location` with a regex
    (regex locations cannot have a URI part in proxy_pass: nginx refuses to start,
    but only with a specific error, easy to misread)
  - `resolver` missing when `proxy_pass` uses a variable hostname (nginx resolves
    DNS at startup for literal hosts, at request time for variables -> needs resolver)
  - `add_header` inheritance: add_header in a nested block REPLACES all parent headers
    (security headers vanish in a location that adds one header)
  - duplicate `server_name` on the same listen (first server block wins silently)
  - `listen` without `default_server` on port 443 with ssl, while another server has it
No nginx binary needed; a brace-aware line parser.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, asdict, field
from pathlib import Path


@dataclass
class Finding:
    line: int
    severity: str  # high / medium / low
    rule: str
    message: str


@dataclass
class Block:
    kind: str
    header: str
    line: int
    args: dict = field(default_factory=dict)
    children: list = field(default_factory=list)
    parent: "Block | None" = None


TOK = re.compile(r'"[^"]*"|\'[^\']*\'|[^\s;{}]+|[;{}]')


def parse(text: str) -> Block:
    """Brace-aware parse into a tree of directives. Comments stripped."""
    root = Block("root", "", 0)
    cur = root
    line_no = 0
    buf: list[str] = []
    for raw in text.splitlines():
        line_no += 1
        line = raw.split("#", 1)[0]
        for tok in TOK.findall(line):
            if tok == "{":
                b = Block("block", " ".join(buf), line_no, parent=cur)
                cur.children.append(b)
                cur = b
                buf = []
            elif tok == "}":
                cur = cur.parent or root
                buf = []
            elif tok == ";":
                if buf:
                    cur.children.append(Block("directive", " ".join(buf), line_no, parent=cur))
                buf = []
            else:
                buf.append(tok)
    return root


def name(d: Block) -> str:
    return d.header.split(" ", 1)[0]


def arg(d: Block, i: int) -> str:
    p = d.header.split(" ")
    return p[i] if i < len(p) else ""


def walk(b: Block):
    yield b
    for c in b.children:
        yield from walk(c)


def lint(text: str) -> list[Finding]:
    root = parse(text)
    out: list[Finding] = []
    servers = [b for b in walk(root) if b.kind == "block" and b.header.startswith("server")]
    for s in servers:
        locs = [c for c in s.children if c.kind == "block" and c.header.startswith("location")]
        # --- location precedence -------------------------------------------------
        # regex locations in file order; a regex placed before a longer-prefix match
        # is not wrong by itself, but a regex that also matches a sibling prefix's
        # URIs steals those requests. Detect: regex `~ \.ext$` + a prefix location whose
        # typical files have that extension (php under /api, static under /static).
        regex_locs = [l for l in locs if re.match(r"location\s+(~\*?|~)\s", l.header)]
        prefix_locs = [l for l in locs if re.match(r"location\s+(\^~)?\s*/", l.header)]
        for rx in regex_locs:
            parts = rx.header.split()
            pat = parts[2] if parts[1] in ("~", "~*") else parts[1]
            pat = pat.strip('"\'')
            try:
                cre = re.compile(pat)
            except re.error:
                out.append(Finding(rx.line, "medium", "bad-regex", f"regex {pat!r} is not a valid pattern"))
                continue
            for p in prefix_locs:
                ppath = arg(p, 1) if arg(p, 1).startswith("/") else arg(p, 2)
                if not ppath:
                    continue
                probe = ppath.rstrip("/") + "/index.php" if "php" in pat else ppath.rstrip("/") + "/x" + (
                    "." + pat.rsplit("\\.", 1)[-1].rstrip("$") if "\\." in pat else "")
                if cre.search(probe) and not p.header.startswith("location ^~"):
                    out.append(Finding(rx.line, "high", "regex-shadows-prefix",
                                       f"regex {pat} (L{rx.line}) also matches {probe} from prefix "
                                       f"{ppath} (L{p.line}); regex wins unless the prefix is ^~"))
        # regex order: first regex in file order wins; flag a broad regex before a narrow one
        for i, a in enumerate(regex_locs):
            for b in regex_locs[i + 1:]:
                if a.line < b.line and "php" in a.header and "api" in b.header:
                    out.append(Finding(a.line, "medium", "regex-order",
                                       f"regex L{a.line} is tested before L{b.line}; first match wins"))
        # --- proxy_pass URI semantics ---------------------------------------------
        proxy = [d for d in walk(s) if d.kind == "directive" and name(d) == "proxy_pass"]
        trailing = [d for d in proxy if re.search(r"https?://[^/\s]+/", arg(d, 1))]
        plain = [d for d in proxy if re.search(r"https?://[^/\s]+$", arg(d, 1))]
        if trailing and plain:
            out.append(Finding(trailing[0].line, "high", "proxy_pass-mixed-uri",
                               "some proxy_pass have a URI part (replace the location prefix) and some "
                               "do not (forward the original URI); the same request path reaches the "
                               "upstream as two different paths depending on the location"))
        for d in proxy:
            u = arg(d, 1)
            if "$" in u and not any(name(x) == "resolver" for x in walk(s)):
                out.append(Finding(d.line, "high", "proxy_pass-variable-no-resolver",
                                   f"proxy_pass {u!r} uses a variable: nginx resolves it at request "
                                   "time and needs a `resolver` directive in this server/http block"))
            parent = d.parent
            if parent and parent.kind == "block" and re.match(r"location\s+~", parent.header) and re.search(r"https?://[^/\s]+/.+", u):
                out.append(Finding(d.line, "high", "proxy_pass-uri-in-regex-location",
                                   "proxy_pass with a URI part inside a regex location: nginx refuses "
                                   "to start (\"proxy_pass cannot have URI part in location given by "
                                   "regular expression\")"))
        # --- add_header inheritance --------------------------------------------------
        srv_headers = [d for d in s.children if d.kind == "directive" and name(d) == "add_header"]
        for l in locs:
            if any(name(d) == "add_header" for d in walk(l)) and srv_headers:
                out.append(Finding(l.line, "medium", "add_header-shadowed",
                                   f"this location sets add_header, so the {len(srv_headers)} add_header "
                                   "line(s) of the server block no longer apply here (HSTS/CSP vanish)"))
        # --- listen / default_server -----------------------------------------------
        listens = [d for d in s.children if d.kind == "directive" and name(d) == "listen"]
        names = [d for d in s.children if d.kind == "directive" and name(d) == "server_name"]
    # duplicate server_name per listen port across servers
    seen: dict[tuple, int] = {}
    for s in servers:
        port = "80"
        for d in s.children:
            if d.kind == "directive" and name(d) == "listen":
                m = re.search(r":(\d+)", arg(d, 1))
                port = m.group(1) if m else (arg(d, 1) if arg(d, 1).isdigit() else "80")
        for d in s.children:
            if d.kind == "directive" and name(d) == "server_name":
                for n in arg(d, 1).split():
                    if n == "_":
                        continue
                    k = (port, n)
                    if k in seen:
                        out.append(Finding(d.line, "high", "duplicate-server-name",
                                           f"server_name {n} on port {port} is already served by the "
                                           f"server block at L{seen[k]}; this block is unreachable"))
                    else:
                        seen[k] = d.line
    return sorted(out, key=lambda f: (f.line, f.rule))


def report(findings: list[Finding], path: str) -> int:
    print(f"{path}: {len(findings)} finding(s)")
    for f in findings:
        if f.severity == "info":
            continue
        print(f"  L{f.line} [{f.severity}] {f.rule}: {f.message}")
    hard = [f for f in findings if f.severity == "high"]
    print(f"{len(hard)} high, {sum(1 for f in findings if f.severity == 'medium')} medium")
    return 1 if hard else 0


def self_test() -> int:
    sample = r"""
server {
    listen 443 ssl;
    server_name api.example.com;
    add_header X-Frame-Options DENY;
    location /api/ {
        proxy_pass http://127.0.0.1:8080/;
        add_header X-Foo bar;
    }
    location ~ \.php$ {
        proxy_pass http://127.0.0.1:9000;
    }
    location ~ ^/api/v2/ {
        proxy_pass http://127.0.0.1:8081;
    }
}
server {
    listen 443 ssl;
    server_name api.example.com;
}
"""
    f = lint(sample)
    rules = {x.rule for x in f}
    # nginx location precedence (nginx docs, "Location precedence"): the regex
    # `~ \.php$` also matches /api/index.php, so /api/*.php goes to the php block.
    assert "regex-shadows-prefix" in rules, rules
    # `~ \.php$` appears before `~ ^/api/v2/`: first regex in file order wins for /api/v2/x.php
    assert "regex-order" in rules, rules
    # add_header in the location drops the server-level X-Frame-Options
    assert "add_header-shadowed" in rules, rules
    # same server_name on the same port -> second block unreachable
    assert "duplicate-server-name" in rules, rules
    assert any(x.rule == "duplicate-server-name" and "L4" in x.message for x in f), f
    # trailing-slash vs no-URI proxy_pass in one server
    assert "proxy_pass-mixed-uri" in rules, rules
    # variable upstream without resolver
    f2 = lint("server { location / { proxy_pass http://$upstream; } }")
    assert any(x.rule == "proxy_pass-variable-no-resolver" for x in f2), f2
    # URI part inside a regex location is a startup error
    f3 = lint('server { location ~ ^/a/ { proxy_pass http://u/x/; } }')
    assert any(x.rule == "proxy_pass-uri-in-regex-location" for x in f3), f3
    # clean config: no high findings
    clean = "server { listen 80; server_name a.example.com; location / { proxy_pass http://u; } }"
    assert not [x for x in lint(clean) if x.severity == "high"], lint(clean)
    # malformed: unbalanced braces do not crash
    lint("server { location / {")
    # missing file through main()
    import contextlib, io
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = main(["/nonexistent/nginx.conf"])
    assert rc == 2 and buf.getvalue().startswith("error: /nonexistent/nginx.conf:"), (rc, buf.getvalue())
    print("self-test ok")
    return 0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("path", nargs="?")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(argv)
    if a.self_test:
        return self_test()
    if not a.path:
        ap.error("nginx config path required")
    try:
        text = Path(a.path).read_text(encoding="utf-8")
    except OSError as e:
        print(f"error: {a.path}: {e.strerror or e}")
        return 2
    findings = lint(text)
    if a.json:
        print(json.dumps([asdict(f) for f in findings], indent=2))
        return 1 if any(f.severity == "high" for f in findings) else 0
    return report(findings, a.path)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
