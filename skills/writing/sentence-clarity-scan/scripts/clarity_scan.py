#!/usr/bin/env python3
"""Readability / clarity metrics with line-level offenders.

Usage:
  python3 clarity_scan.py FILE [FILE ...] [--max-avg 20] [--max-long 0.15] [--json]
  python3 clarity_scan.py --self-test

Stdlib only. Code fences and inline code are ignored.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

PASSIVE = re.compile(
    r"\b(?:is|are|was|were|be|been|being|am)\s+(?:\w+ly\s+)?\w+(?:ed|en|wn|ne)\b", re.I)
NOMINAL = re.compile(r"\b\w+(?:tion|sion|ment|ance|ence|ency|ility|isation|ization)\b", re.I)
WORDY = re.compile(
    r"\b(in order to|due to the fact that|at this point in time|in the event that|"
    r"for the purpose of|with regard to|a number of|is required to)\b", re.I)
SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(])")
VOWEL_GROUP = re.compile(r"[aeiouyAEIOUY]+")


def strip_noise(text: str) -> str:
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"`[^`]*`", " ", text)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"^\s{0,3}#{1,6}\s*", "", text, flags=re.M)
    return text


def syllables(word: str) -> int:
    word = re.sub(r"[^A-Za-z]", "", word)
    if not word:
        return 0
    groups = len(VOWEL_GROUP.findall(word))
    if word.endswith("e") and groups > 1:
        groups -= 1
    return max(groups, 1)


def sentences_with_lines(text: str) -> list[tuple[int, str]]:
    out: list[tuple[int, str]] = []
    for lineno, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("|"):
            continue
        for chunk in SENT_SPLIT.split(line):
            chunk = chunk.strip()
            if len(chunk.split()) >= 3:
                out.append((lineno, chunk))
    return out


def scan(text: str, max_avg: float, max_long: float) -> dict:
    clean = strip_noise(text)
    sents = sentences_with_lines(clean)
    words = re.findall(r"[A-Za-z0-9'\-]+", clean)
    total_words = len(words) or 1
    lengths = [len(s.split()) for _, s in sents]
    long_sents = [(ln, s, len(s.split())) for ln, s in sents if len(s.split()) > 25]
    avg = (sum(lengths) / len(lengths)) if lengths else 0.0
    long_share = (len(long_sents) / len(sents)) if sents else 0.0
    passive = PASSIVE.findall(clean)
    nominal = NOMINAL.findall(clean)
    wordy = WORDY.findall(clean)
    syl = sum(syllables(w) for w in words)
    ease = 206.835 - 1.015 * (total_words / max(len(sents), 1)) - 84.6 * (syl / total_words)
    return {
        "sentences": len(sents), "words": total_words, "avg": round(avg, 1),
        "max_avg": max_avg, "long_count": len(long_sents),
        "long_share": round(long_share, 3), "max_long": max_long,
        "passive": len(passive), "passive_samples": sorted(set(p.lower() for p in passive))[:5],
        "nominal_per_100": round(100 * len(nominal) / total_words, 1),
        "nominal_samples": sorted(set(n.lower() for n in nominal))[:5],
        "wordy": sorted(set(w.lower() for w in wordy))[:5],
        "flesch": round(ease, 1),
        "longest": sorted(long_sents, key=lambda t: -t[2])[:5],
        "ok": avg <= max_avg and long_share <= max_long,
    }


def render(name: str, r: dict) -> str:
    lines = [
        f"{name}",
        f"  sentences        {r['sentences']}   words {r['words']}",
        f"  avg sentence     {r['avg']}  (target <= {r['max_avg']:g})  "
        f"{'ok' if r['avg'] <= r['max_avg'] else 'FAIL'}",
        f"  sentences >25w   {r['long_count']} ({r['long_share'] * 100:.1f}%)  target <= "
        f"{r['max_long'] * 100:g}%  {'ok' if r['long_share'] <= r['max_long'] else 'FAIL'}",
        f"  passive-ish      {r['passive']}  {r['passive_samples']}",
        f"  nominalisations  {r['nominal_per_100']} per 100 words  {r['nominal_samples']}",
        f"  wordy phrases    {r['wordy']}",
        f"  Flesch ease      {r['flesch']}",
    ]
    if r["longest"]:
        lines.append("  longest sentences")
        for ln, s, n in r["longest"]:
            snippet = s if len(s) <= 70 else s[:67] + "..."
            lines.append(f"    L{ln}  {n}w  \"{snippet}\"")
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="*")
    ap.add_argument("--max-avg", type=float, default=20.0)
    ap.add_argument("--max-long", type=float, default=0.15)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    if args.self_test:
        return self_test()
    if not args.files:
        ap.error("give at least one file")

    worst = 0
    results = {}
    for f in args.files:
        text = Path(f).read_text(encoding="utf-8", errors="replace")
        r = scan(text, args.max_avg, args.max_long)
        results[f] = {k: v for k, v in r.items() if k != "longest"}
        if not r["ok"]:
            worst = 1
        if not args.json:
            print(render(f, r))
    if args.json:
        print(json.dumps(results, indent=2))
    return worst


HEAVY = (
    "The implementation of the configuration of the service is required to be performed by "
    "the operator prior to the restarting of the application in order to ensure that the "
    "changes are correctly applied. "
    "In the event that the configuration file is not validated before the restart, the "
    "application may fail to start and the operator is required to review the log files. "
    "Due to the fact that the previous version of the configuration was stored in a backup "
    "location, the restoration of the earlier settings can be performed at this point in time. "
    "The documentation of the procedure is maintained by the operations team."
)
LIGHT = (
    "The operator must configure the service before restarting the app. "
    "Validate the config file first. If validation fails, the app will not start, "
    "so check the logs. The old config is backed up. You can restore it at any time. "
    "The operations team maintains this procedure."
)


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    heavy = scan(HEAVY, 20, 0.15)
    assert heavy["sentences"] == 4, heavy["sentences"]
    assert heavy["avg"] > 25, heavy["avg"]
    assert heavy["long_count"] == 3, heavy["long_count"]
    assert heavy["ok"] is False
    assert heavy["passive"] >= 4, heavy["passive"]
    assert heavy["nominal_per_100"] > 5, heavy["nominal_per_100"]
    assert any("in order to" == w for w in heavy["wordy"]), heavy["wordy"]

    light = scan(LIGHT, 20, 0.15)
    assert light["ok"] is True, light
    assert light["avg"] <= 15, light["avg"]

    # code fences must not count as prose
    fenced = scan("Short one here.\n```\n" + "long line " * 40 + "\n```\nAnother short one.\n", 20, 0.15)
    assert fenced["sentences"] == 2, fenced["sentences"]
    assert fenced["avg"] < 6, fenced["avg"]

    # single sentence must not explode
    one = scan("One sentence only here.", 20, 0.15)
    assert one["sentences"] == 1 and one["ok"] is True

    print("self-test ok")
    return 0


def _file_error(e: OSError, out=None) -> int:
    """One line `error: <file>: <reason>`; return exit code 2."""
    import sys
    print(f"error: {getattr(e, 'filename', None) or e}: {e.strerror or e}",
          file=out if out is not None else sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        raise SystemExit(main(sys.argv[1:]))
    except OSError as e:
        raise SystemExit(_file_error(e))
