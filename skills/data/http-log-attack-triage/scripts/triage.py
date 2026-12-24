#!/usr/bin/env python3
"""Triage a web access log (combined/common format) for attack patterns."""
import argparse
import re
import sys
from collections import defaultdict
from urllib.parse import unquote

LINE = re.compile(r'^(\S+) \S+ \S+ \[([^\]]+)\] "(\S+) (\S+)[^"]*" (\d{3}) \S+')
PATTERNS = [
    ("traversal", re.compile(r'\.\./|%2e%2e|/etc/passwd|/etc/shadow', re.I)),
    ("sqli", re.compile(r"union\s+select|\bor\s+1\s*=\s*1|sleep\(|benchmark\('|%27|--$", re.I)),
    ("cmdi", re.compile(r';\s*(cat|ls|id|wget|curl|nc)\b|\$\(|`', re.I)),
    ("scanner-ua", re.compile(r"sqlmap|nikto|nmap|masscan|zgrab|dirbuster|gobuster", re.I)),
    ("probe-path", re.compile(r"wp-login|wp-admin|xmlrpc\.php|\.env|\.git/|phpmyadmin|shell\.php", re.I)),
]
BENIGN_SHARE = 20.0  # % of an IP's requests that must hit a pattern to be called hostile


def parse(path):
    rows = []
    with open(path, encoding="utf-8", errors="replace") as fh:
        for raw in fh:
            m = LINE.match(raw.strip())
            if not m:
                continue
            ip, ts, method, url, status = m.groups()
            rows.append((ip, ts, method, url, int(status), raw.strip()))
    return rows


def classify(url, ua_line):
    url = unquote(url)
    return [name for name, rx in PATTERNS if rx.search(url) or rx.search(ua_line)]


def triage(rows):
    per = defaultdict(lambda: {"requests": 0, "hits": 0, "err": 0, "evidence": []})
    for ip, ts, method, url, status, raw in rows:
        d = per[ip]
        d["requests"] += 1
        if status >= 400:
            d["err"] += 1
        tags = classify(url, raw)
        if tags:
            d["hits"] += 1
            if len(d["evidence"]) < 5:
                d["evidence"].append(f"{method} {url} by {ip} -> {status} [{','.join(tags)}]")
    table = []
    for ip, d in per.items():
        share = d["hits"] / d["requests"] * 100.0
        verdict = "hostile" if d["hits"] >= 3 and share >= BENIGN_SHARE else "review" if d["hits"] else "benign"
        table.append((ip, d["requests"], d["hits"], share, d["err"], verdict, d["evidence"]))
    table.sort(key=lambda t: (-t[2], -t[3]))
    return table


def report(table):
    print("Triage table")
    print(f"{'IP':<15} {'requests':>8} {'hits':>5} {'share%':>7} {'err4xx5xx':>9}  verdict")
    for ip, req, hits, share, err, verdict, _ in table:
        print(f"{ip:<15} {req:>8} {hits:>5} {share:>7.1f} {err:>9}  {verdict}")
    for ip, req, hits, share, err, verdict, ev in table:
        print(f"{ip} evidence (max 5)")
        for e in ev:
            print("  " + e)


def self_test():
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    assert classify("/../../etc/passwd", "") == ["traversal"], "traversal"
    assert classify("/index.php?id=1%20OR%201=1", "") == ["sqli"], "sqli"
    assert set(classify("/?x=;cat%20/etc/passwd", "")) == {"cmdi", "traversal"}, classify("/?x=;cat%20/etc/passwd", "")
    assert classify("/", 'GET / HTTP/1.1" 200 1234 "-" "Mozilla/5.0"') == [], "benign"
    rows = [("1.1.1.1", "t", "GET", "/index.php?id=1%20OR%201=1", 500, "x"),
            ("1.1.1.1", "t", "GET", "/../../etc/passwd", 404, "x"),
            ("2.2.2.2", "t", "GET", "/", 200, "x")]
    t = triage(rows)
    assert t[0][0] == "1.1.1.1" and t[0][2] == 2 and t[0][5] == "review", t[0]
    assert t[1][0] == "2.2.2.2" and t[1][5] == "benign", t[1]
    print("self-test ok")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--self-test", action="store_true")
    p.add_argument("log", nargs="?")
    a = p.parse_args()
    if a.self_test:
        return self_test()
    if not a.log:
        p.error("log file required")
    rows = parse(a.log)
    if not rows:
        print("0 parseable lines", file=sys.stderr)
        return 1
    report(triage(rows))
    return 0


def _file_error(e: OSError, out=None) -> int:
    """One line `error: <file>: <reason>`; return exit code 2."""
    import sys
    print(f"error: {getattr(e, 'filename', None) or e}: {e.strerror or e}",
          file=out if out is not None else sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except OSError as e:
        raise SystemExit(_file_error(e))
