#!/usr/bin/env python3
"""Check HTTP response headers for missing or weak browser security headers.

Usage:
  python3 header_check.py --headers response.txt [--json]
  python3 header_check.py --url https://example.com [--json]
  python3 header_check.py --self-test

Input file: raw headers, one `Name: value` per line (status line and CRLF tolerated).
Exit 0 when no FAIL, 1 when any FAIL, 2 on input/network error.
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from pathlib import Path


def parse_headers(text: str) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("HTTP/"):
            continue
        if ":" not in line:
            continue
        name, value = line.split(":", 1)
        out.setdefault(name.strip().lower(), []).append(value.strip())
    return out


def check(headers: dict[str, list[str]]) -> list[tuple[str, str, str]]:
    """Return (severity, header, message) findings; severities PASS/WARN/FAIL/INFO."""
    findings: list[tuple[str, str, str]] = []
    get = lambda name: ", ".join(headers.get(name, []))
    csp = get("content-security-policy").lower()

    hsts = get("strict-transport-security")
    if not hsts:
        findings.append(("FAIL", "strict-transport-security", "missing; add max-age=31536000; includeSubDomains"))
    else:
        lower = hsts.lower()
        age = 0
        for part in lower.split(";"):
            part = part.strip()
            if part.startswith("max-age="):
                try:
                    age = int(part.split("=", 1)[1])
                except ValueError:
                    age = 0
        if "max-age" not in lower:
            findings.append(("FAIL", "strict-transport-security", "missing max-age directive"))
        elif age < 15552000:
            findings.append(("WARN", "strict-transport-security", f"max-age={age} is below 180 days (15552000)"))
        else:
            findings.append(("PASS", "strict-transport-security", f"max-age={age}"))

    if not csp:
        findings.append(("FAIL", "content-security-policy", "missing; define default-src 'self' and narrow script-src"))
    else:
        if "unsafe-inline" in csp:
            findings.append(("FAIL", "content-security-policy", "contains 'unsafe-inline'"))
        if "unsafe-eval" in csp:
            findings.append(("FAIL", "content-security-policy", "contains 'unsafe-eval'"))
        if "*" in csp.replace("https://*.", ""):
            findings.append(("WARN", "content-security-policy", "contains wildcard source '*'"))
        if "unsafe-inline" not in csp and "unsafe-eval" not in csp:
            findings.append(("PASS", "content-security-policy", "present"))

    xcto = get("x-content-type-options").lower()
    if xcto == "nosniff":
        findings.append(("PASS", "x-content-type-options", "nosniff"))
    elif not xcto:
        findings.append(("WARN", "x-content-type-options", "missing; add nosniff"))
    else:
        findings.append(("WARN", "x-content-type-options", f"unexpected value '{xcto}'; expected nosniff"))

    xfo = get("x-frame-options").lower()
    if "frame-ancestors" in csp:
        findings.append(("PASS", "x-frame-options", "covered by CSP frame-ancestors"))
    elif xfo in ("deny", "sameorigin"):
        findings.append(("PASS", "x-frame-options", xfo))
    elif not xfo:
        findings.append(("WARN", "x-frame-options", "missing and no CSP frame-ancestors"))
    else:
        findings.append(("WARN", "x-frame-options", f"unexpected value '{xfo}'"))

    ref = get("referrer-policy").lower()
    if not ref:
        findings.append(("WARN", "referrer-policy", "missing; add strict-origin-when-cross-origin"))
    elif ref in ("no-referrer", "same-origin", "strict-origin", "strict-origin-when-cross-origin"):
        findings.append(("PASS", "referrer-policy", ref))
    else:
        findings.append(("WARN", "referrer-policy", f"weak value '{ref}'"))

    acao = get("access-control-allow-origin")
    acac = get("access-control-allow-credentials").lower()
    if acao == "*" and acac == "true":
        findings.append(("FAIL", "access-control-allow-origin", "'*' with credentials true is invalid and dangerous"))
    elif acao == "*":
        findings.append(("INFO", "access-control-allow-origin", "'*' allows any origin to read public responses"))

    server = get("server")
    if server and any(ch.isdigit() for ch in server):
        findings.append(("WARN", "server", f"version disclosed: '{server}'"))
    elif server:
        findings.append(("INFO", "server", server))

    for cookie in headers.get("set-cookie", []):
        lower = cookie.lower()
        missing = [flag for flag in ("secure", "httponly", "samesite=") if flag not in lower]
        name = cookie.split("=", 1)[0].strip()
        if missing:
            findings.append(("WARN", "set-cookie", f"cookie '{name}' missing {', '.join(missing)}"))

    if "permissions-policy" not in headers:
        findings.append(("INFO", "permissions-policy", "not set (optional)"))
    return findings


def render(findings: list[tuple[str, str, str]]) -> str:
    lines = [f"{sev:<4} {header}: {msg}" for sev, header, msg in findings]
    fails = sum(1 for s, _, _ in findings if s == "FAIL")
    warns = sum(1 for s, _, _ in findings if s == "WARN")
    lines.append(f"{len(findings)} checks, {fails} fail, {warns} warn")
    return "\n".join(lines)


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    weak = parse_headers(
        "HTTP/1.1 200 OK\r\nServer: nginx/1.18.0\r\n"
        "Content-Security-Policy: default-src 'self'; script-src 'unsafe-inline' *\r\n"
        "Strict-Transport-Security: max-age=3600\r\n"
        "X-Frame-Options: ALLOWALL\r\n"
        "Set-Cookie: sid=abc; Path=/\r\n"
        "Access-Control-Allow-Origin: *\r\nAccess-Control-Allow-Credentials: true\r\n"
    )
    f = check(weak)
    sevs = {(s, h) for s, h, _ in f}
    assert ("FAIL", "content-security-policy") in sevs, f
    assert ("WARN", "strict-transport-security") in sevs, f
    assert ("WARN", "x-frame-options") in sevs, f
    assert ("WARN", "server") in sevs, f
    assert ("WARN", "set-cookie") in sevs, f
    assert ("FAIL", "access-control-allow-origin") in sevs, f
    assert ("WARN", "x-content-type-options") in sevs, f
    good = parse_headers(
        "Content-Security-Policy: default-src 'self'; frame-ancestors 'none'\r\n"
        "Strict-Transport-Security: max-age=31536000; includeSubDomains\r\n"
        "X-Content-Type-Options: nosniff\r\n"
        "Referrer-Policy: strict-origin-when-cross-origin\r\n"
        "Set-Cookie: sid=abc; Secure; HttpOnly; SameSite=Lax\r\n"
    )
    fg = check(good)
    assert not any(s in ("FAIL", "WARN") for s, _, _ in fg), fg
    assert "checks" in render(fg)
    print("self-test ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--headers")
    ap.add_argument("--url")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if not args.headers and not args.url:
        ap.print_help()
        return 2
    if args.headers:
        try:
            text = Path(args.headers).read_text(encoding="utf-8")
        except Exception as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
    else:
        try:
            req = urllib.request.Request(args.url, method="HEAD", headers={"User-Agent": "header-check/1.0"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                text = "\n".join(f"{k}: {v}" for k, v in resp.headers.items())
        except Exception as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
    findings = check(parse_headers(text))
    if args.json:
        print(json.dumps([{"severity": s, "header": h, "message": m} for s, h, m in findings], indent=2))
    else:
        print(render(findings))
    return 1 if any(s == "FAIL" for s, _, _ in findings) else 0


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
