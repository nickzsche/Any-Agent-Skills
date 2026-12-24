#!/usr/bin/env python3
"""Compare a dependency lockfile against its manifest and report version drift.

Usage:
  python3 lockfile_drift.py --manifest requirements.txt --lockfile requirements.lock
  python3 lockfile_drift.py --manifest package.json --lockfile package-lock.json
  python3 lockfile_drift.py --self-test

Exit 0 in sync, 1 drift, 2 bad input.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

REQ_RE = re.compile(r"^\s*([A-Za-z0-9_.\-]+)\s*(\[[^\]]*\])?\s*(==|>=|<=|~=|>|<|!=)\s*([A-Za-z0-9_.+!]+)")


def norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def parse_requirements(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        m = REQ_RE.match(line)
        if m:
            out[norm(m.group(1))] = f"{m.group(3)}{m.group(4)}"
        else:
            out[norm(line.split()[0])] = "(any)"
    return out


def parse_package_json(path: Path) -> dict[str, str]:
    pkg = json.loads(path.read_text(encoding="utf-8"))
    out: dict[str, str] = {}
    for key in ("dependencies", "devDependencies"):
        for name, spec in (pkg.get(key) or {}).items():
            out[norm(name)] = str(spec)
    return out


def parse_package_lock(path: Path) -> dict[str, str]:
    lock = json.loads(path.read_text(encoding="utf-8"))
    out: dict[str, str] = {}
    packages = lock.get("packages", {})
    if packages:
        for key, meta in packages.items():
            if key and "node_modules/" in key:
                out[norm(key.split("node_modules/")[-1])] = str(meta.get("version", "?"))
    else:
        for name, meta in (lock.get("dependencies") or {}).items():
            out[norm(name)] = str(meta.get("version", "?"))
    return out


def parse_pyproject(text: str) -> dict[str, str]:
    try:
        import tomllib
    except ModuleNotFoundError:
        return {}
    data = tomllib.loads(text)
    out: dict[str, str] = {}
    deps = data.get("project", {}).get("dependencies", [])
    poetry = data.get("tool", {}).get("poetry", {}).get("dependencies", {})
    if isinstance(deps, list):
        for req in deps:
            m = REQ_RE.match(req)
            if m:
                out[norm(m.group(1))] = f"{m.group(3)}{m.group(4)}"
    for name, spec in poetry.items():
        if name == "python":
            continue
        out[norm(name)] = str(spec) if not isinstance(spec, dict) else str(spec.get("version", "(any)"))
    return out


def parse_toml_lock(text: str) -> dict[str, str]:
    """Poetry-style lock: [[package]] name = "..."/ version = "..." blocks."""
    out: dict[str, str] = {}
    name = None
    for line in text.splitlines():
        m = re.match(r'^name\s*=\s*"([^"]+)"', line)
        if m:
            name = norm(m.group(1))
        m = re.match(r'^version\s*=\s*"([^"]+)"', line)
        if m and name:
            out[name] = m.group(1)
    return out


def parse_manifest(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    if path.name == "package.json":
        return parse_package_json(path)
    if path.suffix == ".toml":
        return parse_pyproject(text)
    return parse_requirements(text)


def parse_lockfile(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".json":
        return parse_package_lock(path)
    if path.suffix == ".toml":
        return parse_toml_lock(text)
    # pip-compile style lock: strip operators, keep the resolved version.
    return {k: v.lstrip("=<>~!^") for k, v in parse_requirements(text).items()}


def compare(manifest: dict[str, str], lock: dict[str, str]) -> list[tuple[str, str, str]]:
    drift = []
    for name, spec in manifest.items():
        if spec == "(any)" or name not in lock:
            continue
        if spec.startswith("==") and lock[name] != spec[2:]:
            drift.append((name, spec, lock[name]))
    return sorted(drift)


def lock_only(manifest: dict[str, str], lock: dict[str, str]) -> list[str]:
    return sorted(set(lock) - set(manifest))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--manifest", type=Path)
    ap.add_argument("--lockfile", type=Path)
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if not args.manifest or not args.lockfile:
        ap.error("--manifest and --lockfile are required")
    for kind, path in (("manifest", args.manifest), ("lockfile", args.lockfile)):
        if not path.exists():
            print(f"error: {kind} not found: {path}", file=sys.stderr)
            return 2
    man, lock = parse_manifest(args.manifest), parse_lockfile(args.lockfile)
    if not lock:
        print("error: could not read any pinned packages from the lockfile", file=sys.stderr)
        return 2
    drift = compare(man, lock)
    print(f"{len(lock)} pinned in lockfile")
    if drift:
        print(f"Drift ({len(drift)}):")
        for name, spec, got in drift:
            print(f"  {name}: manifest {spec}, lockfile {got}")
    else:
        print("No drift")
    extra = lock_only(man, lock)
    if extra:
        print(f"Lockfile-only ({len(extra)}): {', '.join(extra)}")
    return 1 if drift else 0


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    m = {"requests": "==2.31.0", "flask": "(any)", "rich": ">=13.0"}
    l = {"requests": "2.32.4", "flask": "3.0.0", "rich": "13.4.2", "urllib3": "2.2.1"}
    assert compare(m, l) == [("requests", "==2.31.0", "2.32.4")]
    assert compare({"a": "==1.0"}, {"a": "1.0"}) == []
    assert compare({"a": "(any)"}, {"a": "9.9.9"}) == []
    assert compare({"r": ">=13.0"}, {"r": "13.4.2"}) == []
    assert compare({"p": "^1.2.3"}, {"p": "1.9.0"}) == []
    assert lock_only(m, l) == ["urllib3"]
    assert parse_package_json  # attribute exists
    assert parse_requirements("requests==2.31.0  # pinned\nflask\n") == {"requests": "==2.31.0", "flask": "(any)"}
    assert parse_toml_lock('[[package]]\nname = "requests"\nversion = "2.32.4"\n') == {"requests": "2.32.4"}
    print("self-test OK")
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
