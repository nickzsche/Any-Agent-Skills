#!/usr/bin/env python3
"""Flag regular expressions that can backtrack catastrophically (ReDoS).

Usage:
  python3 redos_check.py '<pattern>' ['<pattern>' ...]
  python3 redos_check.py --file patterns.txt   # one pattern per line, optional 'name: pattern'
  python3 redos_check.py --self-test

Exit 0 when no risky pattern found, 1 when a pattern shows a risky shape, 2 on usage error.
Stdlib only. Read-only.
"""
from __future__ import annotations

import re
import signal
import sys
from pathlib import Path


def tokenize(pattern: str) -> list[tuple[str, str]]:
    """Split into ('atom', text) / ('group_open', '') / ('group_close', '') / ('quant', q) / ('alt', '|')."""
    toks: list[tuple[str, str]] = []
    i = 0
    while i < len(pattern):
        c = pattern[i]
        if c == "\\" and i + 1 < len(pattern):
            toks.append(("atom", pattern[i : i + 2]))
            i += 2
            continue
        if c == "[":
            j = i + 1
            while j < len(pattern):
                if pattern[j] == "\\":
                    j += 2
                    continue
                if pattern[j] == "]":
                    break
                j += 1
            toks.append(("atom", pattern[i : j + 1]))
            i = j + 1
            continue
        if c == "(":
            toks.append(("group_open", ""))
            i += 1
            continue
        if c == ")":
            toks.append(("group_close", ""))
            i += 1
            continue
        if c == "|":
            toks.append(("alt", "|"))
            i += 1
            continue
        if c in "+*?":
            toks.append(("quant", c))
            i += 1
            continue
        if c == "{":
            m = re.match(r"\{\d+(?:,\d*)?\}", pattern[i:])
            if m:
                toks.append(("quant", m.group(0)))
                i += len(m.group(0))
                continue
        toks.append(("atom", c))
        i += 1
    return toks


def is_unbounded(q: str) -> bool:
    if q in ("+", "*"):
        return True
    if q.startswith("{"):
        return "," in q
    return False


def parse(toks: list[tuple[str, str]], pos: int = 0, in_group: bool = False) -> tuple[dict, int]:
    """Return a group node: {'type':'group','branches':[[item,...],...],'quant':q}."""
    branches: list[list[dict]] = [[]]
    while pos < len(toks):
        kind, val = toks[pos]
        if kind == "group_close" and in_group:
            return {"type": "group", "branches": branches, "quant": ""}, pos + 1
        if kind == "group_open":
            child, pos = parse(toks, pos + 1, True)
        elif kind == "atom":
            child = {"type": "atom", "atom": val, "quant": ""}
            pos += 1
        elif kind == "alt":
            branches.append([])
            pos += 1
            continue
        else:  # stray quantifier at start: treat as literal atom
            child = {"type": "atom", "atom": val, "quant": ""}
            pos += 1
        if pos < len(toks) and toks[pos][0] == "quant":
            child["quant"] = toks[pos][1]
            pos += 1
        branches[-1].append(child)
    return {"type": "group", "branches": branches, "quant": ""}, pos


def kind_of(item: dict) -> str:
    if item["type"] == "atom":
        a = item["atom"]
        return a if a in (r"\w", r"\W", r"\d", r"\D", r"\s", r"\S", ".") else f"lit:{a}"
    return "group"


def overlaps(a: str, b: str) -> bool:
    return a == b or a == "." or b == "."


def first_kind(branch: list[dict]) -> str | None:
    return kind_of(branch[0]) if branch else None


def has_inner_quant(branch: list[dict]) -> bool:
    for item in branch:
        if is_unbounded(item["quant"]):
            return True
        if item["type"] == "group":
            if any(has_inner_quant(b) for b in item["branches"]):
                return True
    return False


def analyze_node(group: dict, findings: list[str]) -> None:
    branches = group["branches"]
    unbounded = is_unbounded(group["quant"])
    # ambiguous alternation inside a quantified group, e.g. (a|a)+ or (a|ab)+
    if unbounded and len(branches) > 1:
        firsts = [first_kind(b) for b in branches]
        if any(f is not None and firsts.count(f) > 1 for f in firsts):
            findings.append("ambiguous alternation under a quantifier")
        else:
            # prefix overlap across branches: "a" is a prefix of "ab"
            flat = ["".join(i.get("atom", "G") for i in b) for b in branches]
            if any(flat[i].startswith(flat[j]) and i != j for i in range(len(flat)) for j in range(len(flat))):
                findings.append("ambiguous alternation under a quantifier")
    for branch in branches:
        # adjacent unbounded quantifiers over overlapping atoms, e.g. .*.* or \w+\w+
        prev: dict | None = None
        for item in branch:
            if item["type"] == "atom" and is_unbounded(item["quant"]) and prev is not None:
                if prev["type"] == "atom" and is_unbounded(prev["quant"]) and overlaps(kind_of(item), kind_of(prev)):
                    findings.append("overlapping adjacent quantifiers")
            prev = item
        # nested unbounded quantifier: quantified group containing an unbounded quantifier
        if group["quant"] and unbounded and has_inner_quant(branch):
            findings.append("nested unbounded quantifier")
    for branch in branches:
        for item in branch:
            if item["type"] == "group":
                analyze_node(item, findings)
    # groups inside a quantified group: (a+)+ parsed as outer group with inner group item
    if unbounded:
        for branch in branches:
            for item in branch:
                if item["type"] == "group" and has_inner_quant(item["branches"]):
                    findings.append("nested unbounded quantifier")


def static_findings(pattern: str) -> list[str]:
    try:
        toks = tokenize(pattern)
        tree, _ = parse(toks)
        findings: list[str] = []
        analyze_node(tree, findings)
        return sorted(set(findings))
    except Exception:
        return []


class _Timeout(Exception):
    pass


def _alarm(_signum, _frame):
    raise _Timeout()


def probe(pattern: str, timeout: float = 0.25) -> str:
    """Run the pattern on adversarial strings; return 'timeout', 'ok' or 'error'."""
    candidates = ["a" * 24 + "!", "a" * 24 + "b", "ab" * 14 + "!", "0" * 24 + "!"]
    try:
        rx = re.compile(pattern)
    except re.error as exc:
        return f"invalid: {exc}"
    old = signal.signal(signal.SIGALRM, _alarm)
    try:
        for text in candidates:
            signal.setitimer(signal.ITIMER_REAL, timeout)
            try:
                rx.search(text)
            except _Timeout:
                return "timeout"
            finally:
                signal.setitimer(signal.ITIMER_REAL, 0)
    finally:
        signal.signal(signal.SIGALRM, old)
    return "ok"


def analyze(pattern: str, do_probe: bool = True) -> dict:
    findings = static_findings(pattern)
    result = {"pattern": pattern, "static": findings, "probe": None}
    if do_probe:
        try:
            result["probe"] = probe(pattern)
        except Exception as exc:  # signal unavailable on some platforms
            result["probe"] = f"skipped: {exc}"
        if result["probe"] == "timeout":
            findings = sorted(set(findings + ["probe timed out on adversarial input"]))
            result["static"] = findings
    return result


def load_patterns(argv: list[str]) -> list[str]:
    if "--file" in argv:
        idx = argv.index("--file")
        path = Path(argv[idx + 1])
        out: list[str] = []
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if ": " in line and line.split(": ", 1)[0].replace("-", "").replace("_", "").isalnum():
                line = line.split(": ", 1)[1]
            out.append(line)
        return out
    skip_next = False
    out = []
    for a in argv:
        if skip_next:
            skip_next = False
            continue
        if a == "--file":
            skip_next = True
            continue
        if a.startswith("--"):
            continue
        out.append(a)
    return out


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    bad = ["(a+)+$", "(a|a)+$", "(a|ab)+$", "(.+)+x", "\\w+\\w+", ".*.*x"]
    good = ["^[a-z0-9-]+$", "^\\d{4}-\\d{2}-\\d{2}$", "(cat|dog)s?", "^\\w+@\\w+\\.\\w+$"]
    for p in bad:
        res = analyze(p)
        assert res["static"], f"expected static finding for {p}: {res}"
    for p in good:
        res = analyze(p, do_probe=False)
        assert not res["static"], f"false positive for {p}: {res}"
    res = analyze("(a+)+$")
    assert res["probe"] == "timeout", f"probe should time out on (a+)+$: {res}"
    assert analyze("^[a-z]+$")["probe"] == "ok"
    print("self-test ok")
    return 0


def main() -> int:
    argv = sys.argv[1:]
    if "--self-test" in argv:
        return self_test()
    if not argv:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    do_probe = "--no-probe" not in argv
    patterns = load_patterns(argv)
    if not patterns:
        print("no patterns given", file=sys.stderr)
        return 2
    risky = 0
    for p in patterns:
        res = analyze(p, do_probe=do_probe)
        if res["static"]:
            risky += 1
        tags = "; ".join(res["static"]) if res["static"] else "no risky shape"
        extra = f" [probe: {res['probe']}]" if res["probe"] and res["probe"] not in ("ok",) else ""
        print(f"{'RISK' if res['static'] else 'ok  '}  {p}  -- {tags}{extra}")
    print(f"{len(patterns)} patterns checked, {risky} risky")
    return 1 if risky else 0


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
