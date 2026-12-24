#!/usr/bin/env python3
"""List secrets kept in the layers and history of a `docker save` image, deleted ones included.

Usage: python3 layer_scan.py [--json] image.tar
       python3 layer_scan.py --self-test

Values are never printed, only their length. Nothing is extracted to disk.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import tarfile

MAX_CONTENT = 1 << 20  # larger files are matched by name only
CONTENT = [
    ("private key", re.compile(rb"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----")),
    ("AWS access key id", re.compile(rb"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("GitHub token", re.compile(rb"\b(?:gh[pousr]_[A-Za-z0-9]{36}|github_pat_\w{40,})")),
    ("Slack token", re.compile(rb"\bxox[abprs]-[0-9A-Za-z-]{10,}")),
    ("npm auth token", re.compile(rb"(?m)^\s*(?://\S+:)?_(?:authToken|password|auth)\s*=\s*[^\s$]")),
]
NAMES = [
    ("env file", re.compile(r"(^|/)\.env(\.(?!example$|sample$|template$|dist$)[\w.-]+)?$")),
    ("cloud or registry credentials", re.compile(
        r"(^|/)(\.aws/credentials|\.docker/config\.json|\.kube/config|\.netrc|\.pypirc|\.git-credentials|\.pgpass|"
        r"application_default_credentials\.json)$")),
    ("SSH private key name", re.compile(r"(^|/)id_(rsa|dsa|ecdsa|ed25519)$")),
    ("git repository, with its whole history", re.compile(r"(^|/)\.git/HEAD$")),
    ("Terraform state", re.compile(r"\.tfstate$")),
]
SECRET_NAME = r"\w*(?:PASSWORD|PASSWD|SECRET|TOKEN|API_?KEY|PRIVATE_KEY|ACCESS_KEY|CREDENTIALS?)\w*"
ASSIGN = re.compile(rf"\b({SECRET_NAME})=(\"[^\"]*\"|'[^']*'|\S+)", re.I)


URL_PASSWORD = ("password in a URL", re.compile(rb"://[^/\s:@$]*:[^/\s@$]+@"))


def redact(command: str) -> str:
    """A build command without its secrets: build arguments, NAME=value pairs, tokens, URL passwords."""
    command = re.sub(r"^(RUN )?\|\d+ .*? (?=/bin/)", r"\1", command, flags=re.S)
    command = ASSIGN.sub(lambda m: m[1] + "=***", command)
    for _, rx in CONTENT[:4] + [URL_PASSWORD]:
        command = rx.sub(b"***", command.encode()).decode()
    return command


def is_value(name: str, value: str) -> bool:
    """False for references such as $TOKEN, *_FILE names and paths under /run/secrets."""
    value = value.strip("\"'")
    return bool(value) and not value.startswith(("$", "/")) and not name.upper().endswith(("_FILE", "_PATH"))


def member_json(tar: tarfile.TarFile, name: str):
    try:
        f = tar.extractfile(name)
    except KeyError:
        f = None
    if f is None:
        raise ValueError(f"no {name} inside; create the file with: docker save IMAGE -o image.tar")
    return json.load(f)


def classify(path: str, layer: tarfile.TarFile, info: tarfile.TarInfo) -> str | None:
    if info.size == 0:
        return None
    for label, rx in NAMES:
        if rx.search(path):
            return label
    if info.size <= MAX_CONTENT:
        data = layer.extractfile(info).read()
        for label, rx in CONTENT:
            if rx.search(data):
                return label
    return None


def scan_image(tar: tarfile.TarFile, entry: dict) -> list[dict]:
    config = member_json(tar, entry["Config"])
    history = config.get("history") or []
    created = [h.get("created_by", "") for h in history if not h.get("empty_layer")]
    found: list[dict] = []
    live: dict[str, dict] = {}  # path -> finding still visible in the running container

    def gone(prefix: str, why: str, itself: bool = True) -> None:
        for p in [p for p in live if p.startswith(prefix + "/" if prefix else "") or (itself and p == prefix)]:
            live.pop(p)["status"] = why

    for n, blob in enumerate(entry["Layers"], 1):
        try:
            raw = tar.extractfile(blob)
            layer = tarfile.open(fileobj=raw, mode="r:*")
        except KeyError:
            raise ValueError(f"layer {n} ({blob}) is missing from the archive") from None
        except tarfile.TarError:
            raise ValueError(f"layer {n} ({blob}) is not a tar or gzip layer (zstd needs Python 3.14)") from None
        with layer:
            members = [(m, re.sub(r"^(\./|/)+", "", m.name)) for m in layer]
            # whiteouts hide files of lower layers only, wherever they stand in this archive
            for m, path in members:
                parent, _, base = path.rpartition("/")
                if base == ".wh..wh..opq":
                    gone(parent, f"deleted in layer {n}", itself=False)
                elif base.startswith(".wh.") and not base.startswith(".wh..wh."):
                    gone(f"{parent}/{base[4:]}" if parent else base[4:], f"deleted in layer {n}")
                elif not m.isdir():
                    gone(path, f"replaced in layer {n}")
            for m, path in members:
                if not m.isfile() or path.rpartition("/")[2].startswith(".wh."):
                    continue
                if what := classify(path, layer, m):
                    live[path] = {"kind": "file", "where": f"layer {n}", "path": path, "what": what,
                                  "status": "visible", "blob": blob,
                                  "created_by": redact(created[n - 1]) if len(created) == len(entry["Layers"]) else ""}
                    found.append(live[path])

    seen = set()
    texts = [("ENV", e) for e in (config.get("config") or {}).get("Env") or []]
    texts += [("history", h.get("created_by", "")) for h in history]
    for where, text in texts:
        for name, value in ASSIGN.findall(text):
            if (name, value.strip("\"'")) not in seen and is_value(name, value):
                seen.add((name, value.strip("\"'")))
                found.append({"kind": "config", "where": where, "path": name, "status": "visible",
                              "what": f"value of {len(value.strip(chr(34) + chr(39)))} characters"})
        for label, rx in CONTENT[:4] + [URL_PASSWORD]:
            hit = rx.search(text.encode())
            if hit and not any(hit.group().decode() in v for _, v in seen):
                seen.add((label, hit.group().decode()))
                found.append({"kind": "config", "where": where, "status": "visible", "what": label,
                              "path": text.partition("=")[0] if where == "ENV" else "(command text)"})
    return found


def scan(path: str) -> dict[str, list[dict]]:
    with open(path, "rb") as fh:
        try:
            with tarfile.open(fileobj=fh, mode="r:*") as tar:
                return {" ".join(e.get("RepoTags") or ["untagged image"]) + f" [{i}]" * (i > 1): scan_image(tar, e)
                        for i, e in enumerate(member_json(tar, "manifest.json"), 1)}
        except (tarfile.TarError, EOFError):
            raise ValueError("not a readable tar archive") from None
        except (json.JSONDecodeError, KeyError, TypeError) as e:
            raise ValueError(f"unexpected image metadata ({type(e).__name__}: {e})") from None


def self_test() -> int:
    import io
    import os
    import tempfile
    assert _file_error(FileNotFoundError(2, "No such file or directory", "x"), out=io.StringIO()) == 2

    def tar_of(files: dict[str, bytes], mode: str = "w") -> bytes:
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode=mode) as t:
            for name, data in files.items():
                info = tarfile.TarInfo(name)
                info.size = len(data)
                t.addfile(info, io.BytesIO(data))
        return buf.getvalue()

    def image(layers: list[dict], env=(), history=(), gz: bool = False) -> list[tuple]:
        files = {f"l{i}": tar_of(x, "w:gz" if gz else "w") for i, x in enumerate(layers)}
        files["c"] = json.dumps({"config": {"Env": list(env)}, "history": list(history)}).encode()
        files["manifest.json"] = json.dumps(
            [{"Config": "c", "RepoTags": ["t:1"], "Layers": [f"l{i}" for i in range(len(layers))]}]).encode()
        return [(f["where"], f["path"], f["status"]) for f in run(tar_of(files))["t:1"]]

    def run(data: bytes):
        fd, p = tempfile.mkstemp()
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(data)
            return scan(p)
        finally:
            os.unlink(p)

    # Expected values follow the OCI image spec, "Whiteouts" and "Opaque Whiteout"
    assert image([{"app/.env": b"A=1"}, {"app/.wh..env": b""}]) == [("layer 1", "app/.env", "deleted in layer 2")]
    assert image([{"app/.env": b"A=1"}, {".wh.app": b""}], gz=True) == [("layer 1", "app/.env", "deleted in layer 2")]
    assert image([{"app/.env": b"A=1"}, {"app/.wh..wh..opq": b""}]) == [("layer 1", "app/.env", "deleted in layer 2")]
    # an opaque marker hides lower layers, not files of its own layer, even when it comes last
    assert image([{"a/old/.env": b"1", "a/.env": b"1"}, {"a/.env": b"2", "a/.wh..wh..opq": b""}]) == [
        ("layer 1", "a/old/.env", "deleted in layer 2"), ("layer 1", "a/.env", "replaced in layer 2"),
        ("layer 2", "a/.env", "visible")]
    assert image([{"./.env": b"1"}, {".env": b""}]) == [("layer 1", ".env", "replaced in layer 2")]
    # app2/ is not below app/
    assert image([{"app2/.env": b"1"}, {".wh.app": b""}]) == [("layer 1", "app2/.env", "visible")]
    # content decides for generic names; a certificate, an empty file and a template are fine
    pem = b"-----BEGIN %s-----\n"
    assert image([{"k.pem": pem % b"RSA PRIVATE KEY", "c.pem": pem % b"CERTIFICATE", ".env.example": b"A=",
                   "x/.env": b"", ".npmrc": b"registry=https://r/\n", "y/.npmrc": b"//r/:_authToken=abc\n",
                   "z/.npmrc": b"//r/:_authToken=${NPM_TOKEN}\n"}]) == [
        ("layer 1", "k.pem", "visible"), ("layer 1", "y/.npmrc", "visible")]
    # build arguments are stored with every RUN; references, *_FILE and public keys are not secrets
    run_line = {"created_by": "RUN |1 NPM_TOKEN=abc /bin/sh -c npm ci # buildkit"}
    assert image([], env=["PATH=/bin", "DB_PASSWORD=x", "DB_PASSWORD_FILE=/run/secrets/db", "GPG_KEY=7169",
                          "API_TOKEN="],
                 history=[run_line, run_line, {"created_by": "RUN curl -H token=$API_TOKEN", "empty_layer": True},
                          {"created_by": "ENV DB_PASSWORD=x", "empty_layer": True}]) == [
        ("ENV", "DB_PASSWORD", "visible"), ("history", "NPM_TOKEN", "visible")]
    url = "DATABASE_URL=postgres://app:hunter2@db/x"
    assert image([], env=[url, "PROXY=http://proxy:3128", "R=redis://:$PASS@h"], history=[{"created_by": "ENV " + url}]) \
        == [("ENV", "DATABASE_URL", "visible")]
    shown = redact("RUN |2 A_TOKEN=s3cret with space B=1 /bin/sh -c git clone https://u:s3cret@h/r && PASSWORD='s3cret x' make")
    assert shown == "RUN /bin/sh -c git clone https***h/r && PASSWORD=*** make", shown
    for bad in (b"not a tar", tar_of({"index.json": b"{}"}), tar_of({"manifest.json": b"{"}),
                tar_of({"manifest.json": b'[{"Config":"c","Layers":["gone"]}]', "c": b"{}"}),
                tar_of({"manifest.json": b'[{"Config":"c","Layers":["l"]}]', "c": b"{}", "l": b"\x28\xb5\x2f\xfd"})):
        try:
            run(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"accepted {bad[:20]!r}")
    print("self-test ok")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="List secrets kept in the layers and history of a docker save image.")
    ap.add_argument("image", nargs="?", metavar="image.tar")
    ap.add_argument("--json", action="store_true", help="also gives the blob and the full build command")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(argv)
    if a.self_test:
        return self_test()
    if not a.image:
        ap.error("give an image archive made with docker save")
    try:
        result = scan(a.image)
    except ValueError as e:
        print(f"error: {a.image}: {e}", file=sys.stderr)
        return 2
    if a.json:
        print(json.dumps(result, indent=2))
    else:
        for name, found in result.items():
            hidden = sum(f["status"] != "visible" for f in found)
            print(f"{name}: {len(found)} finding(s), {hidden} hidden from the running container")
            for f in found:
                print(f"  {f['where']}: {f['path']}: {f['what']}" +
                      (f" ({f['status']}, still in the image)" if f["status"] != "visible" else ""))
                if f.get("created_by"):
                    print(f"    from: {f['created_by'][:100]}")
    return 1 if any(result.values()) else 0


def _file_error(e: OSError, out=None) -> int:
    """One line `error: <file>: <reason>`; return exit code 2."""
    print(f"error: {getattr(e, 'filename', None) or e}: {e.strerror or e}",
          file=out if out is not None else sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except OSError as e:
        raise SystemExit(_file_error(e))
