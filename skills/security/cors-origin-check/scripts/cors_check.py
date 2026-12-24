#!/usr/bin/env python3
"""Review CORS headers for a given origin: wildcard, credentials, origin reflection."""
import argparse
import json

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def check(origin, allow_origin, allow_credentials=None, allow_methods=None,
          allow_headers=None, request_method="GET", request_headers=None):
    if not origin or not origin.startswith("http"):
        raise ValueError("origin must be a full http(s) URL")
    allow_origin = (allow_origin or "").strip()
    allow_credentials = (allow_credentials or "").strip().lower() == "true"
    methods = {m.strip().upper() for m in (allow_methods or "").split(",") if m.strip()}
    headers = {h.strip().lower() for h in (allow_headers or "").split(",") if h.strip()}
    req_headers = {h.strip().lower() for h in (request_headers or "").split(",") if h.strip()}
    findings = []

    if allow_origin == "*":
        if allow_credentials:
            findings.append(("high", "ACAO * with credentials: browsers reject, but fix the config"))
        elif request_method.upper() not in SAFE_METHODS or req_headers:
            findings.append(("high", f"wildcard origin allows any site to send {request_method.upper()} "
                                     "with custom headers to this endpoint"))
        else:
            findings.append(("info", "wildcard origin on a simple read: acceptable for public data only"))
    elif allow_origin == origin:
        findings.append(("medium", "origin reflected verbatim: confirm an allowlist check precedes it"))
    elif allow_origin and allow_origin not in ("null",):
        if origin not in [o.strip() for o in allow_origin.split()]:
            findings.append(("info", "origin not allowed: browser will block"))
    elif allow_origin == "null":
        findings.append(("medium", "ACAO null: allows sandboxed iframes / file:// pages"))

    if allow_credentials and request_method.upper() not in SAFE_METHODS:
        findings.append(("info", f"credentialed {request_method.upper()} allowed: confirm CSRF protection"))
    if "*" in methods:
        findings.append(("medium", "Access-Control-Allow-Methods: * (non-standard, treat as all)"))
    if "*" in headers:
        findings.append(("medium", "Access-Control-Allow-Headers: * (non-standard, reflects any header)"))
    missing = req_headers - headers - {"accept", "accept-language", "content-language", "content-type"}
    if "*" not in headers and missing:
        findings.append(("info", f"requested headers not in allow-list: {', '.join(sorted(missing))}"))
    return {"origin": origin, "allowed": allow_origin == "*" or allow_origin == origin,
            "findings": [{"severity": s, "message": m} for s, m in findings]}


def report(r):
    print(f"origin            {r['origin']}")
    print(f"allowed           {'yes' if r['allowed'] else 'no'}")
    for f in r["findings"]:
        print(f"  [{f['severity']:6}] {f['message']}")
    if not r["findings"]:
        print("  OK")


def self_test():
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    r = check("https://evil.example", "*")
    assert r["allowed"] and r["findings"][0]["severity"] == "info", r
    r = check("https://evil.example", "*", allow_credentials="true")
    assert r["findings"][0]["severity"] == "high", r
    r = check("https://app.example", "https://app.example", request_method="DELETE")
    assert any(f["severity"] == "medium" for f in r["findings"]), r
    r = check("https://evil.example", "null")
    assert any("null" in f["message"] for f in r["findings"]), r
    r = check("https://evil.example", "https://app.example https://other.example")
    assert not r["allowed"] and any("not allowed" in f["message"] for f in r["findings"]), r
    r = check("https://app.example", "https://app.example", request_method="POST",
              request_headers="X-Custom", allow_headers="Content-Type")
    assert any("x-custom" in f["message"] for f in r["findings"]), r
    try:
        check("app.example", "*")
    except ValueError:
        pass
    else:
        raise AssertionError("bad origin not rejected")
    print("self-test ok")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--origin", help="Origin header value from the request")
    ap.add_argument("--acao", help="Access-Control-Allow-Origin response header")
    ap.add_argument("--acac", help="Access-Control-Allow-Credentials response header")
    ap.add_argument("--acam", help="Access-Control-Allow-Methods response header")
    ap.add_argument("--acah", help="Access-Control-Allow-Headers response header")
    ap.add_argument("--method", default="GET", help="request method")
    ap.add_argument("--request-headers", help="comma list of request headers sent")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if not a.origin or a.acao is None:
        ap.error("--origin and --acao are required (use "" for a missing header)")
    r = check(a.origin, a.acao, a.acac, a.acam, a.acah, a.method, a.request_headers)
    if a.json:
        print(json.dumps(r, indent=2))
    else:
        report(r)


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
