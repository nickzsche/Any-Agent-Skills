#!/usr/bin/env python3
"""Word count per Markdown section against a per-section or total budget.

Usage:
  python3 word_budget.py doc.md [--budget 300] [--total 1200] [--json]
  python3 word_budget.py --self-test
"""
from __future__ import annotations

import argparse
import json
import re

WORD_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9'’-]*")


def sections(text: str) -> list[dict]:
    out = []
    title = "(preamble)"
    buf: list[str] = []

    def flush() -> None:
        body = "\n".join(buf)
        out.append({
            "heading": title,
            "level": 0 if title == "(preamble)" else level_holder[0],
            "words": len(WORD_RE.findall(body)),
        })

    level_holder = [0]
    in_code = False
    for line in text.splitlines():
        if line.strip().startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        m = re.match(r"^(#{1,6})\s+(.*)$", line)
        if m:
            flush()
            buf = []
            title = m.group(2).strip()
            level_holder[0] = len(m.group(1))
            continue
        buf.append(line)
    flush()
    return out


def check(text: str, budget: int | None, total: int | None) -> dict:
    secs = sections(text)
    for s in secs:
        s["over"] = bool(budget and s["words"] > budget)
    total_words = sum(s["words"] for s in secs)
    res = {
        "sections": secs,
        "total_words": total_words,
        "per_section_budget": budget,
        "total_budget": total,
        "over_sections": [s for s in secs if s["over"]],
        "total_over": bool(total and total_words > total),
    }
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("path", nargs="?")
    ap.add_argument("--budget", type=int, help="max words per section")
    ap.add_argument("--total", type=int, help="max words overall")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if a.self_test:
        doc = "# Title\none two three\n## Two\nalpha beta\n```\nignored code words here\n```\n## Three\nfour five six seven\n"
        res = check(doc, 3, 6)
        assert res["total_words"] == 9, res
        assert [s["words"] for s in res["sections"]] == [0, 3, 2, 4], res["sections"]
        assert [s["heading"] for s in res["over_sections"]] == ["Three"], res["over_sections"]
        assert res["total_over"] is True
        assert check(doc, None, None)["over_sections"] == []
        print("self-test ok")
        return 0

    if not a.path:
        ap.error("path is required")
    res = check(open(a.path, encoding="utf-8").read(), a.budget, a.total)
    if a.json:
        print(json.dumps(res, indent=2))
    else:
        print(f"Word budget: {a.path}")
        print(f"total words      {res['total_words']}" + (f" (budget {a.total})" if a.total else ""))
        for s in res["sections"]:
            flag = "  OVER" if s["over"] else ""
            print(f"  {s['words']:>5}  {'#' * max(1, s['level']) if s['level'] else '-'} {s['heading']}{flag}")
        if res["total_over"]:
            print(f"total over by {res['total_words'] - a.total} words")
    return 1 if res["over_sections"] or res["total_over"] else 0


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
