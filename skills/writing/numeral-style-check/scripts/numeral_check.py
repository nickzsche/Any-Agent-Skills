#!/usr/bin/env python3
"""Flag numerals in prose that break a style guide (sentence start, one-to-ten rule, unit spacing).

Usage:
  python3 numeral_check.py --file draft.md [--spell-max 10] [--json]
  python3 numeral_check.py --text "3 people came. 20 left." [--json]
  python3 numeral_check.py --self-test
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

SENT_START = re.compile(r"(?:^|[.!?]\s+)(\d+[\w.-]*)", re.M)
SPELL = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven",
         8: "eight", 9: "nine", 10: "ten"}
UNIT_NO_SPACE = re.compile(r"\b\d+(?:\.\d+)?(kg|g|mg|ml|l|km|cm|mm|s|ms|hz|ghz|mhz|mb|gb|kb)\b", re.I)
PERCENT = re.compile(r"\d+\s?%")


def check(text: str, spell_max: int = 10) -> list[dict]:
    findings = []
    for m in SENT_START.finditer(text):
        line = text.count("\n", 0, m.start(1)) + 1
        findings.append({"line": line, "kind": "sentence-start", "text": m.group(1),
                         "fix": f"Rewrite so the sentence does not start with {m.group(1)}, or spell it out."})
    for m in re.finditer(r"(?<![\w.-])\d+(?![\w.%-])", text):
        n = int(m.group())
        if 0 < n <= spell_max:
            ctx = text[max(0, m.start() - 30):m.end() + 30].replace("\n", " ")
            if re.search(r"(?:page|no\.|#|version|v|§|chapter|exercise|problem)\s*$", text[max(0, m.start() - 12):m.start()], re.I):
                continue
            line = text.count("\n", 0, m.start()) + 1
            findings.append({"line": line, "kind": "spell-out", "text": m.group(),
                             "context": ctx.strip(), "fix": f"Spell out: {SPELL[n]}."})
    for m in UNIT_NO_SPACE.finditer(text):
        line = text.count("\n", 0, m.start()) + 1
        findings.append({"line": line, "kind": "unit-spacing", "text": m.group(),
                         "fix": f"Insert a space: {m.group()[:-len(m.group(1))]} {m.group(1)}."})
    for m in PERCENT.finditer(text):
        if " " in m.group():
            line = text.count("\n", 0, m.start()) + 1
            findings.append({"line": line, "kind": "percent-spacing", "text": m.group(),
                             "fix": "Write percent without a space: 25%."})
    return sorted(findings, key=lambda f: (f["line"], f["kind"]))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--file")
    ap.add_argument("--text")
    ap.add_argument("--spell-max", type=int, default=10)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if a.self_test:
        t = "3 people came. They brought 2 dogs weighing 5kg each. About 25 % left. See page 7."
        f = check(t)
        kinds = [x["kind"] for x in f]
        assert "sentence-start" in kinds, f
        ss = next(x for x in f if x["kind"] == "sentence-start")
        assert ss["text"] == "3", ss
        sp = [x for x in f if x["kind"] == "spell-out"]
        assert sorted(x["text"] for x in sp) == ["2", "3"], sp  # 7 is a page ref, 5 is part of a unit
        assert [x["text"] for x in f if x["kind"] == "unit-spacing"] == ["5kg"], f
        assert [x["text"] for x in f if x["kind"] == "percent-spacing"] == ["25 %"], f
        assert check("Seven people came.") == []
        print("self-test ok")
        return 0

    text = Path(a.file).read_text(encoding="utf-8") if a.file else a.text
    if text is None:
        ap.error("pass --file or --text")
    f = check(text, a.spell_max)
    if a.json:
        print(json.dumps(f, indent=2))
        return 0
    if not f:
        print("no numeral style issues")
        return 0
    for x in f:
        ctx = f"  ...{x['context']}..." if "context" in x else ""
        print(f"line {x['line']:>4}  {x['kind']:<17} {x['text']}{ctx}")
        print(f"          {x['fix']}")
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
