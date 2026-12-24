#!/usr/bin/env python3
"""Inventory SSH public keys: type, bits, fingerprint, weak keys, duplicates.

Usage:
  python3 ssh_key_inventory.py ~/.ssh/authorized_keys ~/.ssh/*.pub
  python3 ssh_key_inventory.py ~/.ssh --json
  python3 ssh_key_inventory.py --self-test

Reads authorized_keys, *.pub and known_hosts-style lines. Exit 0 clean, 1 when a
weak key, duplicate or private key block is found, 2 on IO errors.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import struct
import sys
from collections import defaultdict
from pathlib import Path

KEY_TYPES = ("ssh-ed25519", "ssh-rsa", "ssh-dss", "ecdsa-sha2-nistp256",
             "ecdsa-sha2-nistp384", "ecdsa-sha2-nistp521",
             "sk-ssh-ed25519@openssh.com", "sk-ecdsa-sha2-nistp256@openssh.com")
CURVE_BITS = {"nistp256": 256, "nistp384": 384, "nistp521": 521}


def read_string(buf: bytes, off: int) -> tuple[bytes, int]:
    (n,) = struct.unpack(">I", buf[off:off + 4])
    off += 4
    return buf[off:off + n], off + n


def fingerprint(blob: bytes) -> str:
    digest = hashlib.sha256(blob).digest()
    return "SHA256:" + base64.b64encode(digest).decode().rstrip("=")


def key_bits(ktype: str, blob: bytes) -> int | None:
    try:
        t, off = read_string(blob, 0)
        if t.decode() != ktype:
            return None
        if ktype == "ssh-rsa":
            _, off = read_string(blob, off)   # e
            n, _ = read_string(blob, off)     # n
            return int.from_bytes(n, "big").bit_length()
        if ktype == "ssh-ed25519":
            key, _ = read_string(blob, off)
            return len(key) * 8
        if ktype.startswith("ecdsa-sha2-"):
            curve, _ = read_string(blob, off)
            return CURVE_BITS.get(curve.decode(), None)
        if ktype.startswith("sk-ssh-ed25519"):
            _, _ = read_string(blob, off)  # pubkey
            return 256
        if ktype == "ssh-dss":
            return 1024
    except (struct.error, UnicodeDecodeError):
        return None
    return None


def parse_line(line: str) -> dict | None:
    stripped = line.strip()
    if not stripped or stripped.startswith("#"):
        return None
    tokens = stripped.split()
    idx = None
    for i, tok in enumerate(tokens):
        if tok in KEY_TYPES or tok.endswith("-cert-v01@openssh.com"):
            idx = i
            break
    if idx is None or idx + 1 >= len(tokens):
        return None
    ktype = tokens[idx]
    b64 = tokens[idx + 1]
    try:
        blob = base64.b64decode(b64, validate=True)
    except Exception:
        return None
    if not blob:
        return None
    comment = " ".join(tokens[idx + 2:]) if idx + 2 < len(tokens) else ""
    return {"type": ktype, "blob": blob, "comment": comment,
            "bits": key_bits(ktype, blob), "fingerprint": fingerprint(blob),
            "options": " ".join(tokens[:idx])}

def scan_paths(paths: list[str]) -> dict:
    keys = []
    files = 0
    private_blocks = []
    seen_files: set[Path] = set()
    for raw in paths:
        p = Path(raw).expanduser()
        targets: list[Path] = []
        if p.is_dir():
            targets = sorted([f for f in p.iterdir()
                              if f.is_file() and (f.suffix == ".pub" or f.name.startswith("authorized_keys"))])
        elif p.exists():
            targets = [p]
        else:
            raise FileNotFoundError(str(p))
        for f in targets:
            if f in seen_files:
                continue
            seen_files.add(f)
            files += 1
            text = f.read_text(encoding="utf-8", errors="replace")
            if "PRIVATE KEY-----" in text:
                private_blocks.append(str(f))
            for lineno, line in enumerate(text.splitlines(), 1):
                k = parse_line(line)
                if k:
                    k["file"] = str(f)
                    k["line"] = lineno
                    k["issues"] = key_issues(k)
                    k.pop("blob", None)
                    keys.append(k)
    by_fp: dict[str, list[dict]] = defaultdict(list)
    for k in keys:
        by_fp[k["fingerprint"]].append(k)
    for fp, group in by_fp.items():
        if len(group) > 1:
            for k in group:
                if "duplicate" not in k["issues"]:
                    k["issues"].append("duplicate")
    return {"files": files, "keys": keys, "private_blocks": private_blocks,
            "duplicates": {fp: len(g) for fp, g in by_fp.items() if len(g) > 1}}


def key_issues(k: dict) -> list[str]:
    issues = []
    if k["bits"] is None:
        issues.append("unparseable key blob")
    if k["type"] == "ssh-dss":
        issues.append("weak: DSA key")
    elif k["type"] == "ssh-rsa" and (k["bits"] or 0) < 2048:
        issues.append(f"weak: RSA {k['bits']} bits < 2048")
    if k["type"].endswith("-cert-v01@openssh.com"):
        issues.append("certificate, not a raw key")
    return issues


def render(res: dict) -> str:
    lines = [f"{len(res['keys'])} key(s) in {res['files']} file(s)"]
    for k in res["keys"]:
        bits = f"{k['bits']}b" if k["bits"] else "?b"
        status = ", ".join(k["issues"]) if k["issues"] else "ok"
        comment = f"  [{k['comment']}]" if k["comment"] else ""
        lines.append(f"  {k['type']} {bits} {k['fingerprint']} {Path(k['file']).name}:{k['line']} -> {status}{comment}")
    for f in res["private_blocks"]:
        lines.append(f"PRIVATE KEY MATERIAL in {f} — move to 0600 key file")
    if res["duplicates"]:
        for fp, n in sorted(res["duplicates"].items()):
            lines.append(f"DUPLICATE {fp} appears {n}x")
    bad = sum(1 for k in res["keys"] if k["issues"])
    lines.append(f"{bad} key(s) flagged, {len(res['duplicates'])} duplicate fingerprint(s), "
                 f"{len(res['private_blocks'])} file(s) with private keys")
    return "\n".join(lines)


def make_blob(ktype: str, payload: bytes) -> str:
    def s(b: bytes) -> bytes:
        return struct.pack(">I", len(b)) + b
    return base64.b64encode(s(ktype.encode()) + payload).decode()


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    ed = make_blob("ssh-ed25519", struct.pack(">I", 32) + bytes(range(32)))
    rsa_small = make_blob("ssh-rsa", struct.pack(">I", 3) + b"\x01\x00\x01" +
                          struct.pack(">I", 64) + b"\x80" + bytes(63))
    rsa_ok = make_blob("ssh-rsa", struct.pack(">I", 3) + b"\x01\x00\x01" +
                       struct.pack(">I", 257) + b"\x00\x80" + bytes(255))
    k = parse_line(f"ssh-ed25519 {ed} alice@laptop")
    assert k and k["type"] == "ssh-ed25519" and k["bits"] == 256
    assert k["fingerprint"].startswith("SHA256:") and len(k["fingerprint"]) == 50
    assert k["comment"] == "alice@laptop" and key_issues(k) == []
    weak = parse_line(f'command="/bin/true" ssh-rsa {rsa_small} old@host')
    assert weak["options"] == 'command="/bin/true"'
    assert weak["bits"] == 512 and any("weak" in i for i in key_issues(weak))
    good_rsa = parse_line(f"ssh-rsa {rsa_ok} ops")
    assert good_rsa["bits"] == 2048 and key_issues(good_rsa) == []
    assert parse_line("ssh-rsa not-base64!! junk") is None
    assert parse_line("# comment") is None
    assert parse_line("") is None
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        (d / "authorized_keys").write_text(f"ssh-ed25519 {ed} alice\nssh-rsa {rsa_small} bob\nssh-ed25519 {ed} dup\n", encoding="utf-8")
        (d / "other.pub").write_text(f"ssh-rsa {rsa_ok} ops\n", encoding="utf-8")
        (d / "leak.pub").write_text("-----BEGIN " + "OPENSSH PRIVATE KEY-----\nabc\n", encoding="utf-8")
        res = scan_paths([str(d)])
        assert res["files"] == 3 and len(res["keys"]) == 4
        assert len(res["duplicates"]) == 1
        flagged = [k for k in res["keys"] if k["issues"]]
        assert len(flagged) == 3  # two duplicates + one weak
        assert res["private_blocks"] == [str(d / "leak.pub")]
        out = render(res)
        assert "1 duplicate fingerprint(s)" in out and "PRIVATE KEY MATERIAL" in out
        assert json.loads(json.dumps(res))["files"] == 3
        try:
            scan_paths([str(d / "missing.pub")])
            raise AssertionError("missing path should raise")
        except FileNotFoundError:
            pass
    print("self-test ok")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        self_test()
        return 0
    if not args.paths:
        ap.error("at least one file or directory required (or --self-test)")
    try:
        res = scan_paths(args.paths)
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(res, indent=2) if args.json else render(res))
    flagged = any(k["issues"] for k in res["keys"]) or res["private_blocks"]
    return 1 if flagged else 0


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
