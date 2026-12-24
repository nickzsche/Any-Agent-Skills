#!/usr/bin/env python3
"""Estimate spoken time for a talk script split by markdown headings.

Usage:
  python3 talk_time.py talk.md --limit 10
  python3 talk_time.py talk.md --wpm 130 --pause 3 --json
  python3 talk_time.py --self-test
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

HEADING = re.compile(r"^#{1,3}\s+(.*\S)\s*$")
FENCE = re.compile(r"^\s*```")


def count_words(text: str) -> int:
    return len([w for w in text.split() if re.search(r"\w", w)])


def analyze(text: str, wpm: float = 140, pause: float = 2.0,
            demo_seconds: float = 30.0) -> dict:
    if wpm <= 0:
        raise ValueError("wpm must be positive")
    sections: list[dict] = []
    current = {"title": "(intro)", "words": 0, "code_blocks": 0}
    in_fence = False
    for raw in text.splitlines():
        if FENCE.match(raw):
            in_fence = not in_fence
            if in_fence:
                current["code_blocks"] += 1
            continue
        if in_fence:
            continue
        m = HEADING.match(raw)
        if m:
            if current["words"] or current["code_blocks"]:
                sections.append(current)
            current = {"title": m.group(1).strip(), "words": 0, "code_blocks": 0}
            continue
        current["words"] += count_words(raw)
    if current["words"] or current["code_blocks"]:
        sections.append(current)

    for s in sections:
        s["seconds"] = round(s["words"] / wpm * 60 + pause
                             + s["code_blocks"] * demo_seconds,
                             1)
    total = round(sum(s["seconds"] for s in sections), 1)
    return {"sections": sections, "total_seconds": total, "wpm": wpm,
            "pause_seconds": pause, "demo_seconds": demo_seconds}


def clock(seconds: float) -> str:
    s = int(round(seconds))
    return f"{s // 60}:{s % 60:02d}"


def render(result: dict, limit_min: float | None) -> str:
    lines = [f"{'Section':<36} {'Words':>5}  {'Time':>6}"]
    for s in result["sections"]:
        title = s["title"]
        if len(title) > 35:
            title = title[:34] + "…"
        lines.append(f"{title:<36} {s['words']:>5}  {clock(s['seconds']):>6}")
    total = result["total_seconds"]
    lines.append(f"{'Total':<36} {sum(s['words'] for s in result['sections']):>5}"
                 f"  {clock(total):>6}")
    if limit_min is not None:
        limit = limit_min * 60
        diff = total - limit
        if diff > 0:
            cut = math.ceil(diff / 60 * result["wpm"])
            lines.append(f"Over by {clock(diff)} vs limit {clock(limit)} — "
                         f"cut about {cut} words at {result['wpm']:g} wpm")
        else:
            spare = math.floor(-diff / 60 * result["wpm"])
            lines.append(f"Under by {clock(-diff)} vs limit {clock(limit)} — "
                         f"room for about {spare} words at {result['wpm']:g} wpm")
    else:
        lines.append(f"Estimated runtime {clock(total)} at {result['wpm']:g} wpm")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("script", nargs="?", type=Path)
    ap.add_argument("--wpm", type=float, default=140,
                    help="speaking rate in words per minute")
    ap.add_argument("--pause", type=float, default=2.0,
                    help="extra seconds per section for slide changes")
    ap.add_argument("--demo-seconds", type=float, default=30.0,
                    help="assumed live-demo time per fenced code block")
    ap.add_argument("--limit", type=float, default=None,
                    help="time limit in minutes")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if args.self_test:
        text = "# Talk\n## Intro\n" + "word " * 140 + "\n## Demo\n```\ncode\n```\n"
        r = analyze(text, wpm=140, pause=2, demo_seconds=30)
        assert [s["title"] for s in r["sections"]] == ["Intro", "Demo"], r
        assert r["sections"][0]["seconds"] == 62.0, r
        assert r["sections"][1]["words"] == 0 and r["sections"][1]["code_blocks"] == 1
        assert r["sections"][1]["seconds"] == 32.0, r
        assert r["total_seconds"] == 94.0
        two = analyze("## A\n" + "word " * 140 + "\n## B\n" + "word " * 140,
                      wpm=140, pause=2)
        assert two["total_seconds"] == 124.0, two
        out = render(two, 2)
        assert "Over by 0:04" in out and "cut about 10 words" in out, out
        assert analyze("", 140)["sections"] == []
        try:
            analyze("x", wpm=0)
        except ValueError:
            pass
        else:  # pragma: no cover
            raise AssertionError("wpm=0 must fail")
        print("self-test ok")
        return 0

    if args.script is None or not args.script.is_file():
        print("error: pass a markdown script file", file=sys.stderr)
        return 2
    try:
        r = analyze(args.script.read_text(encoding="utf-8"), args.wpm,
                    args.pause, args.demo_seconds)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(r, indent=2))
    else:
        print(render(r, args.limit))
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
