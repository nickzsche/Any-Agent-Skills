#!/usr/bin/env python3
"""Decide which crawler may fetch which URL by RFC 9309, and lint the robots.txt.

Usage: robots_check.py [--agent TOKEN[,FALLBACK...]]... [--url URL]... [--urls FILE] [--json] ROBOTS_TXT

Exit: 0 no high finding, 1 high finding(s), 2 unreadable input.
"""
from __future__ import annotations

import argparse
import json
import re
import string
import sys

UNRESERVED = set(string.ascii_letters + string.digits + "-._~")
LIMIT = 500 * 1024      # RFC 9309 2.5: parsers must read at least 500 KiB, Google stops there
MISSPELLED = {"useragent": "user-agent", "user agent": "user-agent", "disalow": "disallow", "dissallow": "disallow",
              "dissalow": "disallow", "disallaw": "disallow", "diasllow": "disallow", "alow": "allow"}


def normalize(s: str) -> str:
    """RFC 9309 2.2.2: encode non-ASCII octets, decode %XX of unreserved characters."""
    s = re.sub(r"%([0-9A-Fa-f]{2})",
               lambda m: chr(int(m[1], 16)) if chr(int(m[1], 16)) in UNRESERVED else m[0].upper(), s)
    return "".join(c if " " < c < "\x7f" else "".join(f"%{b:02X}" for b in c.encode("utf-8", "surrogateescape")) for c in s)


def url_path(url: str) -> str:
    path = re.sub(r"^[A-Za-z][\w+.-]*://[^/?#]*", "", url).split("#", 1)[0]
    if not path.startswith("/"):
        path = "/" + path
    # a literal * or $ in the URL is matched by %2A / %24 in a rule (RFC 9309 2.2.3)
    return normalize(path).replace("*", "%2A").replace("$", "%24")


def matches(rule: str, path: str) -> bool:
    end = rule.endswith("$")
    parts = normalize(rule[:-1] if end else rule).replace("$", "%24").split("*")
    if not path.startswith(parts[0]):
        return False
    pos = len(parts[0])
    if len(parts) == 1:
        return not end or pos == len(path)
    # leftmost match for the middle parts is always enough, so no regex and no backtracking
    for part in parts[1:-1]:
        pos = path.find(part, pos)
        if pos < 0:
            return False
        pos += len(part)
    if end:
        return len(path) - len(parts[-1]) >= pos and path.endswith(parts[-1])
    return path.find(parts[-1], pos) >= 0


class Robots:
    def __init__(self, data: bytes):
        self.findings: list[dict] = []
        self.groups: list[dict] = []    # {"agents": [(token, line)], "rules": [(kind, path, line)]}
        if len(data) > LIMIT:
            self.add("high", "too-large", 1, f"{len(data)} bytes; Google ignores everything after 500 KiB")
        if data.startswith((b"\xff\xfe", b"\xfe\xff")):
            self.add("high", "not-utf8", 1, "UTF-16 file; crawlers expect UTF-8 and will find no rule in it")
        text = data.decode("utf-8-sig", "surrogateescape")
        if re.match(r"\s*<(!doctype|html|\?xml)", text, re.I):
            self.add("high", "not-robots", 1, "this is an HTML page, not a robots.txt; crawlers find no rule in it and fetch everything")
        self.parse(re.split(r"\r\n|\r|\n", text))
        self.lint()

    def add(self, sev, rule, line, msg):
        self.findings.append({"severity": sev, "rule": rule, "line": line, "message": msg})

    def parse(self, lines):
        group, between = None, None     # between: what stood after the last user-agent line
        for n, raw in enumerate(lines, 1):
            line = raw.split("#", 1)[0].strip()
            if not line:
                if group and not group["rules"] and not raw.strip():
                    between = between or "a blank line"
                continue
            key, colon, val = line.partition(":")
            key, val = key.strip().lower(), val.strip()
            if not colon:
                self.add("high", "no-colon", n, f"'{line}' has no colon; RFC parsers skip the line")
                continue
            if key in MISSPELLED:
                self.add("high", "misspelled", n, f"'{key}' is not '{MISSPELLED[key]}'; some crawlers guess it, the others skip the line")
                continue
            if key == "user-agent":
                if group is None or group["rules"]:
                    group, between = {"agents": [], "rules": []}, None
                    self.groups.append(group)
                elif between:
                    self.add("high", "merged-group", n,
                             f"only {between} separates this from user-agent {group['agents'][-1][0]!r} (line {group['agents'][-1][1]});"
                             " there is no rule in between, so both share the rules below")
                    between = None
                token = re.match(r"[A-Za-z_-]*", val)[0]
                if val != "*" and token != val:
                    got = f"read as '{token}' by Google, not matched by strict parsers" if token else "matches no crawler"
                    self.add("medium", "bad-token", n, f"user-agent '{val}': only letters, - and _ are allowed; {got}")
                group["agents"].append((("*" if val[:1] == "*" else token).lower(), n))
            elif key in ("allow", "disallow"):
                if group is None:
                    self.add("high", "outside-group", n, f"{key} before the first user-agent line is ignored")
                    continue
                group["rules"].append((key, val, n))
                if val and val[0] not in "/*":
                    self.add("high", "no-slash", n, f"{key} '{val}' never matches: every path starts with /")
            else:
                if group and not group["rules"]:
                    between = between or f"'{key}'"
                if key == "noindex":
                    self.add("high", "unsupported", n, "noindex has no effect in robots.txt; send a robots meta tag or X-Robots-Tag, and let the page be crawled")
                elif key == "crawl-delay":
                    self.add("low", "unsupported", n, "crawl-delay is not in RFC 9309 and Google ignores it")
                elif key not in ("sitemap", "host", "clean-param"):
                    self.add("low", "unsupported", n, f"'{key}' is not part of RFC 9309; most crawlers skip it")

    def rules_for(self, agent: str):
        """(group name, rules). All groups with the same token are merged; * only if there is none."""
        for token in [a.strip().lower() for a in agent.split(",")] + ["*"]:
            hit = [g for g in self.groups if any(t == token for t, _ in g["agents"])]
            if hit:
                return token, [r for g in hit for r in g["rules"]]
        return None, []

    def decide(self, agent: str, url: str) -> dict:
        name, rules = self.rules_for(agent)
        path = url_path(url)
        out = {"agent": agent, "url": url, "group": name, "allowed": True, "rule": None, "line": None}
        if path == "/robots.txt":
            return out | {"rule": "implicit"}
        # longest rule wins, whatever the order; allow wins a tie
        hit = max((r for r in rules if r[1] and matches(r[1], path)),
                  key=lambda r: (len(normalize(r[1])), r[0] == "allow"), default=None)
        return out if hit is None else out | {"allowed": hit[0] == "allow", "rule": f"{hit[0]}: {hit[1]}", "line": hit[2]}

    def lint(self):
        _, star = self.rules_for("*")
        blocked = {p for k, p, _ in star if k == "disallow" and p}
        done = set()
        for g in self.groups:
            for token, n in g["agents"]:
                if token in done or token in ("*", ""):
                    continue
                done.add(token)
                _, own = self.rules_for(token)
                have = {p for k, p, _ in own if k == "disallow"}
                if "/" in have:
                    continue
                lost = sorted(blocked - have)
                if lost:
                    self.add("medium", "star-not-inherited", n,
                             f"{token} obeys only its own group; not blocked for it: {', '.join(lost[:4])}{' ...' if len(lost) > 4 else ''}")
        self.findings.sort(key=lambda f: (f["line"], f["rule"]))


def self_test() -> int:
    def ok(text, agent, url):
        return Robots(text.encode()).decide(agent, url)["allowed"]

    # RFC 9309 section 5.1, with the access described in its text
    rfc = ("User-Agent: *\nDisallow: *.gif$\nDisallow: /example/\nAllow: /publications/\n\n"
           "User-Agent: foobot\nDisallow:/\nAllow:/example/page.html\nAllow:/example/allowed.gif\n\n"
           "User-Agent: barbot\nUser-Agent: bazbot\nDisallow: /example/page.html\n\nUser-Agent: quxbot\n\n")
    for agent, url, want in [
        ("any", "/publications/x", True), ("any", "/example/x", False), ("any", "/a/b.gif", False),
        ("any", "/a/b.gif?x", True), ("foobot", "/example/page.html", True), ("foobot", "/example/allowed.gif", True),
        ("FooBot", "/other", False), ("barbot", "/example/page.html", False), ("bazbot", "/example/page.html", False),
        ("bazbot", "/example/b.gif", True), ("quxbot", "/example/page.html", True), ("foobot", "/robots.txt", True)]:
        assert ok(rfc, agent, url) is want, (agent, url)
    # RFC 9309 section 5.2, longest match
    assert not ok("User-Agent: foobot\nAllow: /example/page/\nDisallow: /example/page/disallowed.gif", "foobot",
                  "https://example.com/example/page/disallowed.gif")
    # RFC 9309 figure 2 (merged groups), figure 4 and 6 (encoding)
    assert not ok("user-agent: E\ndisallow: /foo\nuser-agent: E\ndisallow: /baz", "E", "/baz")
    only = "user-agent: b\ndisallow: /\nallow: %s\n"
    for rule, url in [("/foo/bar/\u30c4", "/foo/bar/%E3%83%84"), ("/foo/bar/%E3%83%84", "/foo/bar/\u30c4"),
                      ("/foo/bar/%62%61%7A", "/foo/bar/baz"), ("/path/file-with-a-%2A.html", "/path/file-with-a-*.html"),
                      ("/path/foo-%24", "https://www.example.com/path/foo-$")]:
        assert ok(only % rule, "b", url), rule
    assert not ok(only % "/path/a-%2A.html", "b", "/path/a-x.html")
    # Google robots.txt documentation, "URL matching based on path values"
    for rule, yes, no in [
        ("/fish", "/fish /fish.html /fish/salmon.html /fishheads", "/Fish.asp /catfish /?id=fish"),
        ("/fish/", "/fish/ /fish/?id=anything", "/fish /fish.html /Fish/Salmon.asp"),
        ("/*.php", "/filename.php /folder/filename.php?parameters /filename.php/", "/ /windows.PHP"),
        ("/*.php$", "/filename.php /folder/filename.php", "/filename.php?parameters /filename.php/ /filename.php5"),
        ("/fish*.php", "/fish.php /fishheads/catfish.php?parameters", "/Fish.PHP")]:
        assert all(ok(only % rule, "b", u) for u in yes.split()), rule
        assert not any(ok(only % rule, "b", u) for u in no.split()), rule
    # same page, "Order of precedence for rules"
    for rules, url, want in [("allow: /folder\ndisallow: /folder", "/folder/page", True),
                             ("allow: /page\ndisallow: /*.htm", "/page.htm", False),
                             ("allow: /$\ndisallow: /", "/", True), ("allow: /$\ndisallow: /", "/page.htm", False)]:
        assert ok("user-agent: *\n" + rules, "x", url) is want, rules
    # $ must not let the last part overlap an earlier one
    assert not matches("/a*a$", "/a") and matches("/a*a$", "/aa")
    # fallback order: Googlebot-News uses its own group, else Googlebot
    assert not ok("user-agent: googlebot\ndisallow: /\n", "Googlebot-News,Googlebot", "/x")
    # a token is compared whole, not as a substring
    assert ok("user-agent: bot\ndisallow: /\n", "Googlebot", "/x")

    def rules(text):
        r = Robots(text if isinstance(text, bytes) else text.encode())
        return {(f["rule"], f["line"]) for f in r.findings}
    assert rules(rfc) == {("star-not-inherited", 11), ("star-not-inherited", 12), ("star-not-inherited", 15)}
    assert rules("user-agent: a\n\nuser-agent: *\ndisallow: /\n") == {("merged-group", 3)}
    # robots_test.cc ID_LineSyntax_Groups_OtherRules: a sitemap line does not close a group
    assert rules("user-agent: a\nsitemap: https://e.com/s\nuser-agent: *\ndisallow: /\n") == {("merged-group", 3)}
    assert rules("user-agent: a\nuser-agent: b\ndisallow: /\n") == set()
    assert rules("user-agent: a\ndisallow:\n\nuser-agent: *\ndisallow: /x\n") == {("star-not-inherited", 1)}
    assert rules("disallow: /\nuser-agent: *\ndisallow: tmp/\nDisalow: /x\nnoindex: /y\nallow /z\n") == {
        ("outside-group", 1), ("no-slash", 3), ("misspelled", 4), ("unsupported", 5), ("no-colon", 6)}
    # malformed: HTML page, UTF-16, empty, BOM before the first line
    assert ("not-robots", 1) in rules("<!doctype html><html></html>")
    assert ("not-utf8", 1) in rules("user-agent: *".encode("utf-16"))
    assert rules("") == set() and ok("", "x", "/a")
    assert not ok("\ufeffuser-agent: *\r\ndisallow: /", "x", "/a")
    print("self-test ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("robots", nargs="?", metavar="ROBOTS_TXT")
    ap.add_argument("--agent", action="append", default=[], help="product token; add fallbacks after commas")
    ap.add_argument("--url", action="append", default=[])
    ap.add_argument("--urls", help="file with one URL or path per line")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if not a.robots:
        ap.error("give a robots.txt file")
    path = a.robots
    try:
        with open(path, "rb") as fh:
            robots = Robots(fh.read())
        if a.urls:
            path = a.urls
            with open(path, encoding="utf-8", errors="surrogateescape") as fh:
                a.url += [x.strip() for x in fh if x.strip()]
    except OSError as exc:
        print(f"error: {path}: {exc.strerror}", file=sys.stderr)
        return 2
    done = [robots.decide(agent, url) for agent in a.agent or ["*"] for url in a.url]
    high = sum(f["severity"] == "high" for f in robots.findings)
    if a.json:
        print(json.dumps({"decisions": done, "findings": robots.findings}, indent=2))
        return 1 if high else 0
    for d in done:
        why = f"line {d['line']}: {d['rule']}" if d["line"] else "always allowed" if d["rule"] else "no rule matches"
        group = f"group {d['group']}" if d["group"] else "no group"
        print(f"{'ALLOW' if d['allowed'] else 'BLOCK'}  {d['agent']}  {d['url']}  ({group}, {why})")
    for f in robots.findings:
        print(f"{a.robots}:{f['line']} [{f['severity']}] {f['rule']}: {f['message']}")
    print(f"{len(done)} decisions, {len(robots.findings)} findings, {high} high")
    return 1 if high else 0


if __name__ == "__main__":
    raise SystemExit(main())
