#!/usr/bin/env python3
"""Lint systemd .service units for common production mistakes.

Usage:
  python3 systemd_unit_lint.py /etc/systemd/system/*.service [--strict]
  python3 systemd_unit_lint.py --self-test

Checks: missing ExecStart, oneshot with Restart=always, no Restart policy, root
service, missing WorkingDirectory for relative ExecStart, absent hardening
(NoNewPrivileges, ProtectSystem, PrivateTmp).

Exit 0 when no errors (warnings allowed unless --strict), 1 when errors, 2 on IO.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

HARDENING = ["NoNewPrivileges", "ProtectSystem", "PrivateTmp", "ProtectHome"]


def parse_unit(text: str) -> dict[str, dict[str, str]]:
    sections: dict[str, dict[str, str]] = {}
    current = None
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith(("#", ";")):
            continue
        if s.startswith("[") and s.endswith("]"):
            current = s[1:-1]
            sections.setdefault(current, {})
            continue
        if current and "=" in s:
            key, val = s.split("=", 1)
            sections[current][key.strip()] = val.strip()
    return sections


def lint_unit(path: str, text: str) -> list[dict]:
    sec = parse_unit(text)
    service = sec.get("Service", {})
    unit = sec.get("Unit", {})
    findings: list[dict] = []

    def add(sev: str, check: str, msg: str) -> None:
        findings.append({"file": path, "severity": sev, "check": check, "message": msg})

    if not service:
        add("error", "no-service-section", "missing [Service] section")
        return findings
    exec_start = service.get("ExecStart", "")
    if not exec_start:
        add("error", "missing-execstart", "ExecStart is empty")
    elif exec_start.startswith(("/", "!", "-", "@", "+", ":")):
        pass
    elif not exec_start.startswith("%"):
        add("warn", "relative-execstart", "ExecStart is not an absolute path")
        if "WorkingDirectory" not in service:
            add("error", "no-workdir", "relative ExecStart without WorkingDirectory")
    utype = service.get("Type", "simple")
    restart = service.get("Restart", "")
    if utype == "oneshot" and restart == "always":
        add("error", "oneshot-restart", "Type=oneshot with Restart=always restarts forever")
    if not restart and utype != "oneshot":
        add("warn", "no-restart", "no Restart= policy; a crash leaves the unit dead")
    user = service.get("User", "root")
    if user in ("root", "0"):
        add("warn", "runs-as-root", f"User={user}; run as a dedicated account if possible")
    for key in HARDENING:
        if key not in service:
            add("warn", "no-hardening", f"{key}= not set")
    if "Environ" in service or service.get("EnvironmentFile", "").startswith("~"):
        pass
    if "$" in service.get("ExecStart", "") and "sh -c" not in service.get("ExecStart", ""):
        add("warn", "shell-vars", "ExecStart uses shell variables without sh -c; systemd does not expand per-command env")
    _ = unit
    return findings


def render(results: list[dict]) -> str:
    if not results:
        return "no findings"
    lines = []
    for f in results:
        lines.append(f"{f['file']}: {f['severity']} [{f['check']}] {f['message']}")
    errs = sum(1 for f in results if f["severity"] == "error")
    warns = len(results) - errs
    lines.append(f"{len(results)} finding(s): {errs} error(s), {warns} warning(s)")
    return "\n".join(lines)


SAMPLE_GOOD = """\
[Unit]
Description=Good worker

[Service]
Type=simple
User=app
ExecStart=/usr/bin/python3 /srv/app/worker.py
WorkingDirectory=/srv/app
Restart=on-failure
NoNewPrivileges=true
ProtectSystem=strict
PrivateTmp=true
ProtectHome=true
"""

SAMPLE_BAD = """\
[Service]
Type=oneshot
ExecStart=python3 worker.py
Restart=always
"""


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    good = lint_unit("good.service", SAMPLE_GOOD)
    assert good == [], good
    bad = lint_unit("bad.service", SAMPLE_BAD)
    checks = {f["check"] for f in bad}
    assert {"relative-execstart", "no-workdir", "oneshot-restart",
            "runs-as-root", "no-hardening"} <= checks, checks
    assert any("User=root" in f["message"] for f in bad)
    missing = lint_unit("empty.service", "[Unit]\nDescription=x\n")
    assert any(f["check"] == "no-service-section" for f in missing)
    out = render(bad)
    assert "bad.service: error" in out and "finding(s):" in out
    assert render([]) == "no findings"
    # Parse: continuation-free key=value with = in value
    sec = parse_unit("[Service]\nExecStart=/usr/bin/x --flag=a=b\nRestart=on-failure\n")
    assert sec["Service"]["ExecStart"] == "/usr/bin/x --flag=a=b"
    # Per-command env var usage flagged
    env = lint_unit("env.service", SAMPLE_GOOD.replace("/srv/app/worker.py", "/srv/app/worker.py $PORT"))
    assert any(f["check"] == "shell-vars" for f in env)
    print("self-test ok")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--strict", action="store_true", help="treat warnings as errors")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        self_test()
        return 0
    if not args.paths:
        ap.error("one or more .service files required (or --self-test)")
    results: list[dict] = []
    for raw in args.paths:
        p = Path(raw)
        try:
            results.extend(lint_unit(str(p), p.read_text(encoding="utf-8", errors="replace")))
        except Exception as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
    print(render(results))
    errors = sum(1 for f in results if f["severity"] == "error")
    warns = len(results) - errors
    bad = errors > 0 or (args.strict and warns > 0)
    return 1 if bad else 0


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
