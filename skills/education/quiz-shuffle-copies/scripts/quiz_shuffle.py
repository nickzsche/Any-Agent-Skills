#!/usr/bin/env python3
"""Turn a list of questions and choices into a printable, shuffled quiz and key.

Usage:
  python3 quiz_shuffle.py questions.csv --seed 7 [--copies 2] [--format md]
  python3 quiz_shuffle.py --self-test

CSV columns: question,answer,wrong1,wrong2,wrong3 (answer first; choices are
shuffled). Each copy gets its own seed (seed + copy number) and answer key.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import random
import sys


def read_rows(text: str) -> list[dict]:
    rows = list(csv.DictReader(io.StringIO(text)))
    rows = [r for r in rows if any((v or "").strip() for v in r.values())]
    if not rows or "question" not in rows[0] or "answer" not in rows[0]:
        raise ValueError("CSV needs columns: question,answer,wrong1[,wrong2[,wrong3]]")
    return rows


def make_copy(rows: list[dict], seed: int) -> dict:
    rng = random.Random(seed)
    qs = []
    for r in rows:
        choices = [r["answer"]] + [r.get(f"wrong{i}", "") for i in (1, 2, 3)]
        choices = [c for c in choices if c.strip()]
        rng.shuffle(choices)
        qs.append({"question": r["question"], "choices": choices,
                   "answer": chr(65 + choices.index(r["answer"]))})
    return {"seed": seed, "questions": qs}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file", nargs="?")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--copies", type=int, default=1)
    ap.add_argument("--format", choices=["text", "md"], default="text")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if args.self_test:
        text = ("question,answer,wrong1,wrong2,wrong3\n"
                "Capital of France?,Paris,Lyon,Marseille,Nice\n2+2?,4,3,5,6\n")
        rows = read_rows(text)
        a = make_copy(rows, 1)
        b = make_copy(rows, 2)
        assert {q["answer"] for q in a["questions"]} <= {"A", "B", "C", "D"}
        assert a["questions"][0]["choices"] != b["questions"][0]["choices"], "seeds did not change order"
        assert len(a["questions"][1]["choices"]) == 4
        assert make_copy(rows, 1)["questions"][0]["choices"] == a["questions"][0]["choices"], "same seed differs"
        print("self-test ok")
        return 0

    try:
        text = open(args.file).read() if args.file else sys.stdin.read()
        rows = read_rows(text)
    except (ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    copies = [make_copy(rows, args.seed + i) for i in range(args.copies)]
    if args.json:
        print(json.dumps(copies, indent=2))
        return 0
    for cp in copies:
        title = f"Quiz (seed {cp['seed']})"
        if args.format == "md":
            print(f"## {title}\n")
            for i, q in enumerate(cp["questions"], 1):
                print(f"{i}. {q['question']}")
                for L, c in zip("ABCD", q["choices"]):
                    print(f"   - [ ] {L}. {c}")
                print()
            print("Key: " + " ".join(f"{i}.{q['answer']}" for i, q in enumerate(cp["questions"], 1)))
        else:
            print(title)
            for i, q in enumerate(cp["questions"], 1):
                print(f"{i}. {q['question']}")
                for L, c in zip("ABCD", q["choices"]):
                    print(f"   {L}. {c}")
            print("Key: " + " ".join(f"{i}.{q['answer']}" for i, q in enumerate(cp["questions"], 1)))
            print()
    return 0


def _file_error(e: OSError, out=None) -> int:
    """One line `error: <file>: <reason>`; return exit code 2."""
    import sys
    print(f"error: {getattr(e, 'filename', None) or e}: {e.strerror or e}",
          file=out if out is not None else sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except OSError as e:
        raise SystemExit(_file_error(e))
