#!/usr/bin/env python3
"""Group Python tracebacks in a log by their innermost frames.

Usage:
  python3 stack_trace_fingerprint.py crash.log [--depth 3] [--top 20]
  python3 stack_trace_fingerprint.py --self-test

Exit 0 on success, 2 when the file cannot be read.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from collections import Counter

TRACEBACK = "Traceback (most recent call last):"
FRAME_RE = re.compile(r'^\s*File "(?P<file>[^"]+)", line \d+, in (?P<func>\S+)')
EXC_RE = re.compile(r"^(?P<type>[A-Za-z_][\w.]*(?:Error|Exception|Warning|Interrupt|Exit|Iteration)|KeyboardInterrupt)\b:?\s*(?P<msg>.*)$")


def parse_tracebacks(text: str, depth: int) -> list[dict]:
    blocks: list[dict] = []
    cur = None
    for line in text.splitlines():
        if line.strip().startswith(TRACEBACK):
            if cur and cur["frames"]:
                blocks.append(cur)
            cur = {"frames": [], "exc": "Unknown"}
            continue
        if cur is None:
            continue
        m = FRAME_RE.match(line)
        if m:
            cur["frames"].append((os.path.basename(m.group("file")), m.group("func")))
            continue
        if cur["frames"]:
            if line[:1].isspace() or not line.strip():
                continue  # source line or caret under the frame
            if line.startswith(("During handling", "The above exception")):
                cur = None
                continue
            em = EXC_RE.match(line) or re.match(r"^([A-Za-z_][\w.]*)\s*:", line)
            cur["exc"] = em.group(1) if em else line.strip()[:60]
            blocks.append(cur)
            cur = None
    if cur and cur["frames"]:
        blocks.append(cur)
    out = []
    for b in blocks:
        frames = b["frames"][-depth:]
        out.append({"sig": tuple(frames), "exc": b["exc"]})
    return out


def group(parsed: list[dict]) -> list[dict]:
    counts: Counter[tuple] = Counter()
    total = 0
    for p in parsed:
        counts[(p["sig"], p["exc"])] += 1
        total += 1
    groups = []
    for (sig, exc), n in counts.items():
        groups.append({"sig": sig, "exc": exc, "count": n, "pct": (n / total * 100) if total else 0.0})
    groups.sort(key=lambda g: (-g["count"], g["exc"], g["sig"]))
    return groups


def render(groups: list[dict], total: int, top: int) -> str:
    if not groups:
        return "no tracebacks found"
    lines = []
    for g in groups[:top]:
        path = " -> ".join(f"{f}:{fn}" for f, fn in g["sig"])
        lines.append(f"{g['count']:>4}x {g['pct']:>5.1f}%  {g['exc']}  [{path}]")
    shown = min(top, len(groups))
    lines.append(f"{total} tracebacks in {len(groups)} group(s), top {shown} shown")
    return "\n".join(lines)


def analyze(text: str, depth: int = 3, top: int = 20) -> tuple[list[dict], int]:
    groups = group(parse_tracebacks(text, depth))
    total = sum(g["count"] for g in groups)
    return groups, total


SAMPLE = """\
2026-03-01 10:00:01 ERROR request failed
Traceback (most recent call last):
  File "/srv/app/api.py", line 88, in get_user
    return DB.load(uid)
  File "/srv/app/db.py", line 41, in load
    row = conn.execute(sql, params).fetchone()
  File "/srv/app/pool.py", line 19, in execute
    raise TimeoutError("pool exhausted after 5s")
TimeoutError: pool exhausted after 5s

2026-03-01 10:00:04 ERROR request failed
Traceback (most recent call last):
  File "/srv/app/api.py", line 88, in get_user
    return DB.load(uid)
  File "/srv/app/db.py", line 41, in load
    row = conn.execute(sql, params).fetchone()
  File "/srv/app/pool.py", line 19, in execute
    raise TimeoutError("pool exhausted after 5s")
TimeoutError: pool exhausted after 5s

2026-03-01 10:01:12 ERROR job failed
Traceback (most recent call last):
  File "/srv/app/worker.py", line 12, in run_job
    parse(payload)
  File "/srv/app/parse.py", line 7, in parse
    return json.loads(payload)
  File "/usr/lib/python3.12/json/__init__.py", line 346, in loads
    return _default_decoder.decode(s)
ValueError: Expecting value: line 1 column 1 (char 0)
"""


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    groups, total = analyze(SAMPLE, depth=3)
    assert total == 3 and len(groups) == 2
    first = groups[0]
    assert first["count"] == 2 and first["exc"] == "TimeoutError"
    assert first["sig"] == (("api.py", "get_user"), ("db.py", "load"), ("pool.py", "execute"))
    assert groups[1]["sig"] == (("worker.py", "run_job"), ("parse.py", "parse"), ("__init__.py", "loads"))
    second = groups[1]
    assert second["count"] == 1 and second["exc"] == "ValueError"
    assert second["sig"][1] == ("parse.py", "parse")
    # Depth changes the signature (line numbers dropped, only innermost kept)
    shallow, _ = analyze(SAMPLE, depth=1)
    assert all(len(g["sig"]) == 1 for g in shallow)
    assert shallow[0]["sig"] == (("pool.py", "execute"),)
    # Custom exception without standard suffix
    custom = "Traceback (most recent call last):\n  File \"x.py\", line 1, in f\n    raise MyProblem('x')\nMyProblem: x\n"
    g2, t2 = analyze(custom)
    assert t2 == 1 and g2[0]["exc"] == "MyProblem"
    assert analyze("INFO all good\n")[1] == 0
    assert render([], 0, 20) == "no tracebacks found"
    assert "pool.py:execute" in render(groups, total, 20)
    print("self-test ok")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("path", nargs="?")
    ap.add_argument("--depth", type=int, default=3, help="innermost frames kept in signature")
    ap.add_argument("--top", type=int, default=20)
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        self_test()
        return 0
    if not args.path:
        ap.error("log path required (or --self-test)")
    if args.depth < 1:
        ap.error("--depth must be >= 1")
    try:
        with open(args.path, encoding="utf-8", errors="replace") as fh:
            text = fh.read()
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    groups, total = analyze(text, args.depth, args.top)
    print(render(groups, total, args.top))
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
