#!/usr/bin/env python3
"""Verify an HMAC webhook signature in constant time.

Usage:
  python3 verify_webhook.py --secret SECRET --payload body.json --signature 'sha256=...'
  echo -n '{"a":1}' | python3 verify_webhook.py --secret SECRET --signature ... -
  python3 verify_webhook.py --self-test
Exit 0 = valid, 1 = invalid, 2 = bad input.
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import sys


def normalize(sig: str, algo: str) -> str:
    sig = sig.strip()
    if sig.lower().startswith(algo + "="):
        sig = sig.split("=", 1)[1]
    return sig.lower()


def verify(secret: bytes, payload: bytes, signature: str, algo: str = "sha256") -> bool:
    expected = hmac.new(secret, payload, getattr(hashlib, algo)).hexdigest()
    got = normalize(signature, algo)
    if len(got) != len(expected):
        return False
    return hmac.compare_digest(expected, got)


def selftest() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    secret, payload = b"test-secret", b'{"event":"ping"}'
    good = hmac.new(secret, payload, hashlib.sha256).hexdigest()
    assert verify(secret, payload, good)
    assert verify(secret, payload, "sha256=" + good.upper())
    assert not verify(secret, payload, good[:-1] + ("0" if good[-1] != "0" else "1"))
    assert not verify(b"other", payload, good)
    assert not verify(secret, payload + b" ", good)
    assert not verify(secret, payload, "junk")
    print("self-test ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("path", nargs="?")
    ap.add_argument("--secret")
    ap.add_argument("--signature")
    ap.add_argument("--algo", default="sha256", choices=["sha256", "sha512", "sha1", "md5"])
    ap.add_argument("--payload")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return selftest()
    if not a.secret or not a.signature or not (a.path or a.payload):
        ap.error("--secret, --signature and payload (file, --payload, or '-') are required")
    if a.algo in ("sha1", "md5"):
        print(f"warning: {a.algo} is weak; prefer sha256 or sha512", file=sys.stderr)
    if a.payload is not None:
        payload = a.payload.encode()
    elif a.path == "-":
        payload = sys.stdin.buffer.read()
    else:
        payload = open(a.path, "rb").read()
    valid = verify(a.secret.encode(), payload, a.signature, a.algo)
    print("VALID" if valid else "INVALID")
    return 0 if valid else 1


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
