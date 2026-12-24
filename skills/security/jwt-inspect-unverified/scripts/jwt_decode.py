#!/usr/bin/env python3
"""Parse a JWT (unverified) and report its header and claims with expiry status.

Usage:
  python3 jwt_decode.py <token> [--json]
  python3 jwt_decode.py --self-test

WARNING: this does not verify the signature. Never trust the output for
auth decisions — use it to inspect a token you already have.
"""
from __future__ import annotations

import argparse
import base64
import json
import sys
import time


def b64url_decode(s: str) -> bytes:
    s += "=" * (-len(s) % 4)
    return base64.urlsafe_b64decode(s)


def decode(token: str) -> dict:
    parts = token.strip().split(".")
    if len(parts) != 3:
        raise ValueError("a JWT has three dot-separated parts")
    header = json.loads(b64url_decode(parts[0]))
    payload = json.loads(b64url_decode(parts[1]))
    out = {"header": header, "payload": payload, "signature_bytes": len(b64url_decode(parts[2]))}
    now = time.time()
    for k, label in (("exp", "expires"), ("nbf", "not-before"), ("iat", "issued")):
        if isinstance(payload.get(k), (int, float)):
            out[label] = {"unix": payload[k], "iso": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(payload[k]))}
    if "expires" in out:
        out["expired"] = now > payload["exp"]
        out["seconds_to_expiry"] = round(payload["exp"] - now)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("token", nargs="?")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if args.self_test:
        def enc(d):
            return base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b"=").decode()
        exp = int(time.time()) + 3600
        tok = f"{enc({'alg': 'HS256', 'typ': 'JWT'})}.{enc({'sub': 'u1', 'exp': exp})}.sig"
        d = decode(tok)
        assert d["header"]["alg"] == "HS256" and d["payload"]["sub"] == "u1", d
        assert d["expired"] is False and 3500 < d["seconds_to_expiry"] <= 3600, d
        old = f"{enc({'alg': 'none'})}.{enc({'sub': 'u1', 'exp': int(time.time()) - 10})}."
        assert decode(old)["expired"] is True
        try:
            decode("a.b")
            raise AssertionError("2-part token accepted")
        except ValueError:
            pass
        print("self-test ok")
        return 0

    if not args.token:
        ap.error("token required")
    try:
        d = decode(args.token)
    except (ValueError, json.JSONDecodeError) as e:
        print(f"error: not a JWT ({e})", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(d, indent=2))
        return 0
    print("Header :", json.dumps(d["header"]))
    print("Claims :", json.dumps(d["payload"]))
    for label in ("issued", "not-before", "expires"):
        if label in d:
            print(f"{label:<8}: {d[label]['iso']}  ({d[label]['unix']})")
    if "expired" in d:
        print("Status :", "EXPIRED" if d["expired"] else f"valid for {d['seconds_to_expiry']} s")
    print("(signature NOT verified)")
    return 0


def _file_error(e: OSError, out=None) -> int:
    """One line `error: <file>: <reason>`; return exit code 2."""
    import sys
    print(f"error: {getattr(e, 'filename', None) or e}: {e.strerror or e}",
          file=out if out is not None else sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except OSError as e:
        raise SystemExit(_file_error(e))
