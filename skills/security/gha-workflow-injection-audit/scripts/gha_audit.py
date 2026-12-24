#!/usr/bin/env python3
"""Find script injection, untrusted checkouts, movable action tags and wide tokens in
GitHub Actions workflows. Reads files only: no network, no YAML library.

Usage:
  python3 gha_audit.py .                      # repo root, uses .github/workflows
  python3 gha_audit.py ci.yml [more.yml ...] [--min medium] [--json]
  python3 gha_audit.py --self-test

Exit 0 when nothing at or above --min is found, 1 when something is, 2 on bad input.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

LEVELS = {"high": 3, "medium": 2, "low": 1}
# events a stranger can cause that run with the base repository's secrets and token
PRIVILEGED = {"pull_request_target", "workflow_run", "issue_comment", "issues", "discussion",
              "discussion_comment", "workflow_call"}
# https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions
# "Understanding the risk of script injections": contexts ending in body, default_branch, email,
# head_ref, label, message, name, page_name, ref and title are attacker controlled.
SOURCES = r"(?:issue|comment|review|discussion|pull_request|head_commit|commits|pages|workflow_run)"
TAINTED = re.compile(
    r"github\.head_ref\b"
    rf"|github\.event\.(?!pull_request\.(?:base|milestone|labels)\b|issue\.(?:milestone|labels)\b){SOURCES}\b"
    r"[\w.*\[\]-]*\.(?:body|default_branch|email|label|message|name|page_name|ref|title|head_branch|display_title)\b"
    r"|toJSON\(\s*github(?:\.event)?\s*\)", re.I)
# these return true/false, so the untrusted text never reaches the shell
BOOLEAN = re.compile(r"\b(?:contains|startsWith|endsWith)\((?:[^()']|'[^']*')*\)|[\w.]+\s*[!=]=\s*(?:'[^']*'|[\w.]+)", re.I)
# run: is a shell script, script: is actions/github-script, command: is used by retry actions
SHELL_KEYS = ("run", "script", "command")
EXPR = re.compile(r"\$\{\{(.*?)\}\}", re.S)
KEY = re.compile(r"^(\s*(?:- +)?)(['\"]?)([\w-]+)\2:(?:\s+(.*))?$")
HEAD_REF = re.compile(r"github\.head_ref|pull_request\.head\.(?:sha|ref)|workflow_run\.head_(?:sha|branch)|refs/pull/", re.I)
PR_FETCH = re.compile(r"\bgh\s+pr\s+checkout\b|git\s+fetch\s+.*\bpull/", re.I)


def region(lines: list[str], i: int, col: int, flush_list: bool = False) -> int:
    """End (exclusive) of the value of the key at line i, column col: deeper or blank lines.
    flush_list: YAML also allows a list value whose dashes line up with the key."""
    j = i + 1
    while j < len(lines):
        text = lines[j].lstrip()
        indent = len(lines[j]) - len(text)
        if text and not (indent > col or (flush_list and indent == col and text.startswith("- "))):
            break
        j += 1
    return j


def keys(lines: list[str]) -> list[tuple[int, int, str, str, int]]:
    """(line, column, key, inline value, end) for every mapping key outside block text."""
    out = []
    i = skip = 0
    for i, line in enumerate(lines):
        if i < skip or line.lstrip().startswith("#"):
            continue
        m = KEY.match(line)
        if not m:
            continue
        col, value = len(m[1]), (m[4] or "").strip()
        end = region(lines, i, col, flush_list=not value or value.startswith("#"))
        out.append((i, col, m[3], value, end))
        if re.match(r"[|>][+-]?\d?[+-]?(\s+#.*)?$", value):
            skip = end  # text of a run: | block is not YAML
    return out


def tainted(expr: str, env: dict[str, str]) -> str | None:
    expr = BOOLEAN.sub("", expr)
    m = TAINTED.search(expr)
    if m:
        return m[0]
    m = re.search(r"\benv\.(\w+)", expr)
    return f"env.{m[1]} (= {env[m[1]]})" if m and m[1] in env else None


def triggers(lines: list[str], ks: list) -> set[str]:
    for i, col, key, value, end in ks:
        if key == "on" and col == 0:
            if value and not value.startswith("#"):
                return set(re.findall(r"\w+", value.split("#")[0]))
            names = [(m[1], m[2]) for m in (re.match(r"^(\s*(?:- *)?)(\w+)", l) for l in lines[i + 1:end]) if m]
            return {n for prefix, n in names if prefix == names[0][0]}
    return set()


def audit(text: str) -> list[dict]:
    lines = text.expandtabs().splitlines()
    ks = keys(lines)
    events = triggers(lines, ks)
    privileged = sorted(events & PRIVILEGED)
    via = f" (runs on {', '.join(privileged)})" if privileged else ""
    out: list[dict] = []

    def add(level: str, line: int, rule: str, msg: str) -> None:
        out.append({"line": line + 1, "level": level, "rule": rule, "message": msg})

    env: dict[str, str] = {}
    for i, col, key, _, end in ks:
        if key == "env":
            for j, _, name, value, _ in ks:
                if i < j < end:
                    for e in EXPR.findall(value):
                        if tainted(e, {}):
                            env[name] = e.strip()

    is_workflow = any(k == "jobs" and c == 0 for _, c, k, _, _ in ks)
    for i, col, key, value, end in ks:
        if key in SHELL_KEYS:
            body = "\n".join(lines[i:end])  # an expression may span lines
            for m in EXPR.finditer(body):
                hit = tainted(m[1], env)
                if hit:
                    add("high" if privileged or not is_workflow else "medium", i + body.count("\n", 0, m.start()),
                        "injection", f"{hit} is pasted into {key}: before it runs{via}")
            for j in range(i, end):
                if privileged and PR_FETCH.search(lines[j]):
                    add("high", j, "untrusted-checkout", f"fetches pull request code{via}")
        elif key == "uses":
            ref = value.split(" #")[0].strip().strip("'\"")
            if ref.startswith("actions/checkout@") and privileged:
                # the step starts at its dash: the nearest line above that is indented less than `uses`
                start = i
                while start > 0 and not re.match(r"\s*- ", lines[start]):
                    start -= 1
                dash = len(lines[start]) - len(lines[start].lstrip())
                for j in range(start, region(lines, start, dash)):
                    if re.match(r"\s*ref:", lines[j]) and HEAD_REF.search(lines[j]):
                        add("high", j, "untrusted-checkout", f"checks out pull request code{via}")
            if ref.startswith("./") or re.match(r"(actions|github)/", ref):
                continue
            if ref.startswith("docker://"):
                if "@sha256:" not in ref:
                    add("medium", i, "unpinned", f"{ref} has no @sha256 digest")
            elif not re.search(r"@[0-9a-f]{40}$", ref):
                add("medium", i, "unpinned", f"{ref} is a movable tag or branch, pin the 40-character commit")
        elif key == "permissions" and value.split("#")[0].strip() == "write-all":
            add("medium", i, "permissions", "write-all gives every scope to every step")

    if is_workflow and not any(k == "permissions" and c == 0 for _, c, k, _, _ in ks):
        jobs = next(((i, e) for i, c, k, _, e in ks if k == "jobs" and c == 0))
        inside = [(c, k) for i, c, k, _, _ in ks if jobs[0] < i < jobs[1]]
        first = min((c for c, _ in inside), default=0)
        level2 = min((c for c, _ in inside if c > first), default=0)
        n_jobs = sum(c == first for c, _ in inside)
        if sum(k == "permissions" and c == level2 for c, k in inside) < n_jobs:
            add("low", jobs[0], "permissions", "no permissions: block, the token gets the repository default")
    return sorted(out, key=lambda f: (-LEVELS[f["level"]], f["line"]))


def collect(arg: str) -> list[Path]:
    p = Path(arg)
    if not p.is_dir():
        return [p]
    base = p / ".github" / "workflows" if (p / ".github" / "workflows").is_dir() else p
    found = sorted(f for f in base.iterdir() if f.suffix in (".yml", ".yaml") and f.is_file())
    if not found:
        raise ValueError(f"error: {arg}: no workflow files found")
    return found


def self_test() -> int:
    import io
    assert _file_error(FileNotFoundError(2, "No such file or directory", "x"), out=io.StringIO()) == 2

    def rules(body: str, on: str = "issues", top: str = "permissions: {}\n") -> list[tuple[int, str, str]]:
        return [(f["line"], f["level"], f["rule"]) for f in audit(f"on: {on}\n{top}jobs:\n  a:\n    steps:\n{body}")]

    # quoting does not help: the text is replaced before the shell starts
    assert rules('      - run: echo "${{ github.event.issue.title }}"\n') == [(6, "high", "injection")]
    block = "      - run: |\n          set -e\n          # ${{ github.event.issue.body }}\n        env:\n          X: ${{ github.event.issue.title }}\n"
    assert rules(block) == [(8, "high", "injection")]  # comment in the script counts, env: does not
    # reading the variable is safe, pasting env.X back in is not
    safe = "      - env:\n          T: ${{ github.event.issue.title }}\n        run: echo "
    assert rules(safe + '"$T"\n') == []
    assert rules(safe + '"${{ env.T }}"\n') == [(8, "high", "injection")]
    assert rules("      - run: |\n          echo ${{ inputs.x ||\n            github.head_ref }}\n") == [(7, "high", "injection")]
    # numbers, hashes and true/false results carry no attacker text
    for ok in ("github.event.issue.number", "github.event.pull_request.head.sha", "github.event.repository.name",
               "github.event.pull_request.base.ref", "contains(github.event.comment.body, '/deploy (x)')",
               "github.head_ref == 'main'"):
        assert rules(f"      - run: echo ${{{{ {ok} }}}}\n") == [], ok
    for bad in ("github.head_ref || github.ref_name", "github.event.pull_request.head.ref",
                "github.event.commits[0].message", "toJSON(github.event)", "github.event.workflow_run.head_branch"):
        assert rules(f"      - run: echo ${{{{ {bad} }}}}\n") == [(6, "high", "injection")], bad
    # plain pull_request from a fork has no secrets: lower level
    pr = "      - run: echo ${{ github.head_ref }}\n"
    assert rules(pr, "[push, pull_request]") == [(6, "medium", "injection")]
    co = "      - uses: actions/checkout@v4\n        with:\n          ref: ${{ github.event.pull_request.head.sha }}\n"
    assert rules(co, "pull_request_target") == [(8, "high", "untrusted-checkout")]
    assert rules(co, "pull_request") == []
    assert rules("      - uses: a/b@v1\n") == [(6, "medium", "unpinned")]
    assert rules("      - uses: a/b@" + "0a" * 20 + " # v1\n      - uses: ./local\n") == []
    assert rules("      - run: 'true'\n", top="") == [(2, "low", "permissions")]
    multi = "'on':\n  pull_request_target:\n    types: [opened]\n  push:\njobs:\n"
    assert triggers(multi.splitlines(), keys(multi.splitlines())) == {"pull_request_target", "push"}
    # a list may line up with its key; `- cron` under schedule: is not an event
    flush = "on:\n- pull_request_target\n- push\njobs:\n"
    assert triggers(flush.splitlines(), keys(flush.splitlines())) == {"pull_request_target", "push"}
    cron = "on:\n  schedule:\n  - cron: '0 0 * * *'\njobs:\n"
    assert triggers(cron.splitlines(), keys(cron.splitlines())) == {"schedule"}
    assert audit("not a workflow") == []
    print("self-test ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="*", help="workflow files, or a repository root")
    ap.add_argument("--min", choices=list(LEVELS), default="low", help="lowest level to report")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if not a.paths:
        ap.error("give a repository root or workflow files")
    result = {}
    try:
        for f in [f for p in a.paths for f in collect(p)]:
            result[str(f)] = [x for x in audit(f.read_text(encoding="utf-8"))
                              if LEVELS[x["level"]] >= LEVELS[a.min]]
    except UnicodeDecodeError:
        print(f"error: {f}: not a UTF-8 text file", file=sys.stderr)
        return 2
    except ValueError as e:
        print(e, file=sys.stderr)
        return 2
    total = sum(len(v) for v in result.values())
    if a.json:
        print(json.dumps(result, indent=2))
    else:
        for name, found in result.items():
            for x in found:
                print(f"{name}:{x['line']}: {x['level'].upper()} {x['rule']}: {x['message']}")
        print(f"{len(result)} file(s), {total} finding(s)")
    return 1 if total else 0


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
