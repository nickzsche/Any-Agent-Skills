#!/usr/bin/env python3
"""Count hedging language in a draft and report per 1,000 words."""
import argparse
import json
import re
import sys
from collections import Counter

HEDGES = re.compile(
    r"\b(may|might|could|possibly|perhaps|somewhat|arguably|presumably|"
    r"i think|i feel|it seems|tends? to|in some ways|to some extent|"
    r"relatively|generally|typically)\b",
    re.I,
)


def audit(text):
    words = len(re.findall(r"\w+", text))
    lines = []
    total = 0
    for n, line in enumerate(text.splitlines(), 1):
        found = [m.group(0).lower() for m in HEDGES.finditer(line)]
        if found:
            total += len(found)
            lines.append((n, found))
    rate = total / words * 1000.0 if words else 0.0
    verdict = "confident" if rate < 3 else "hesitant" if rate <= 8 else "evasive"
    return {"words": words, "hedges": total, "per_1000": rate, "verdict": verdict, "lines": lines}


def report(r):
    print(f"words            {r['words']}")
    print(f"hedges           {r['hedges']}")
    print(f"per 1000 words   {r['per_1000']:.1f}")
    print("verdict: " + r["verdict"])
    if r["lines"]:
        print("top lines:")
        for n, found in r["lines"][:10]:
            print(f"  L{n}: " + ", ".join(found))


def self_test():
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    r = audit("This may work and might fail. The mayor is here.")
    assert r["hedges"] == 2, r
    assert abs(r["per_1000"] - 200.0) < 0.1, r
    assert r["verdict"] == "evasive", r
    assert audit("The system reduces cost and ships faster.")["hedges"] == 0
    assert audit("The system reduces cost and ships faster.")["verdict"] == "confident"
    print("self-test ok")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--self-test", action="store_true")
    p.add_argument("file", nargs="?")
    p.add_argument("--json", action="store_true")
    a = p.parse_args()
    if a.self_test:
        return self_test()
    if not a.file:
        p.error("file required")
    with open(a.file, encoding="utf-8", errors="replace") as fh:
        r = audit(fh.read())
    if r["words"] == 0:
        print("0 words", file=sys.stderr)
        return 1
    if a.json:
        print(json.dumps(r, indent=2))
    else:
        report(r)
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
