#!/usr/bin/env python3
"""Flag numbers in prose that are followed by punctuation or a sentence end."""
import argparse
import json
import re

NUM = re.compile(r"(?<![\w.])(\d[\d,]*(?:\.\d+)?)(?![\w])")
YEAR = re.compile(r"^(19|20)\d{2}$")
ORDINAL = re.compile(r"^\d+(st|nd|rd|th)$", re.I)
# anything directly after the number that makes it "about something"
UNIT = re.compile(r"^\s?(?:%|percent|px|pt|em|rem|ms|s|sec|seconds?|minutes?|hours?|days?|"
                  r"weeks?|months?|years?|km|m|cm|mm|kg|g|mg|lb|lbs|oz|l|ml|gb|mb|kb|tb|"
                  r"usd|eur|try|x|k|r|\$|€|£|TL)(?![A-Za-z])", re.I)
CURRENCY_BEFORE = re.compile(r"[$€£]\s*$")
# words that may follow a number without being its unit
NOT_A_UNIT = set("""last next this that every each ago earlier later more less
""".split())


def audit(text):
    if not text or not text.strip():
        raise ValueError("empty text")
    flags, count = [], 0
    for m in NUM.finditer(text):
        count += 1
        num = m.group(1)
        after, before = text[m.end():], text[:m.start()]
        if YEAR.match(num) or ORDINAL.match(num):
            continue
        if CURRENCY_BEFORE.search(before) or UNIT.match(after):
            continue
        w = re.match(r"\s?([A-Za-z]+)", after)
        if w and w.group(1).lower() not in NOT_A_UNIT:  # a noun follows: it is the unit
            continue
        flags.append({"number": num, "context": text[max(0, m.start() - 30):m.end() + 20].strip()})
    return {"numbers": count, "bare": flags}


def report(r):
    print(f"numbers           {r['numbers']}")
    print(f"bare              {len(r['bare'])}")
    for f in r["bare"]:
        print(f"  {f['number']:>10}   ...{f['context']}...")


def self_test():
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    assert not audit("Revenue grew 40 % to 2.5 million USD in 2024.")["bare"]
    assert not audit("We have 3 servers, 12 cats and the 3rd floor.")["bare"]
    r = audit("Revenue grew 40 last year, from 30 to 40.")
    assert [f["number"] for f in r["bare"]] == ["40", "40"], r   # "last" is no unit; "to 40." ends bare
    assert [f["number"] for f in audit("grew by 40 percent, up from 30.")["bare"]] == ["30"]
    r = audit("Cost: 12.")
    assert [f["number"] for f in r["bare"]] == ["12"], r
    assert not audit("Paid $12 and 5 EUR.")["bare"]
    try:
        audit("  ")
    except ValueError:
        pass
    else:
        raise AssertionError("empty text not rejected")
    print("self-test ok")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--text")
    ap.add_argument("--file")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    text = open(a.file, encoding="utf-8").read() if a.file else a.text
    if not text:
        ap.error("--text or --file required")
    r = audit(text)
    if a.json:
        print(json.dumps(r, indent=2))
    else:
        report(r)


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
