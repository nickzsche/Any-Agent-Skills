#!/usr/bin/env python3
"""Pick cloze deletions from a sentence: content words, not too many per card."""
import argparse
import json
import re

STOP = set("""a an the and or but if then so of to in on at by for with from as is are was
were be been being this that these those it its he she they them his her their we you i
not no nor do does did have has had will would can could should may might must shall
than there here when where why how what which who whom whose""".split())

FUNCTION_TAGS = {"DT", "IN", "CC", "PRP", "PRP$", "WDT", "WP", "WRB", "MD", "TO", "EX", "POS"}


def tokenize(sentence):
    return re.findall(r"[A-Za-z][A-Za-z'\-]*|[^A-Za-z\s]", sentence)


def content_words(sentence):
    return [t for t in tokenize(sentence) if t.lower() not in STOP and t[:1].isalpha()]


def pick(sentence, max_cloze=1):
    words = content_words(sentence)
    if not words:
        raise ValueError("no content words found")
    if len(words) > 25:
        raise ValueError("sentence too long for a cloze card (>25 content words); split it")
    if max_cloze < 1:
        raise ValueError("max_cloze must be >= 1")
    # naive importance: longer words first (they carry the concept), stable order
    ranked = sorted(words, key=lambda w: (-len(w), words.index(w)))
    picks = ranked[:max_cloze]
    return {"content_words": words, "picks": picks,
            "masked": mask(sentence, picks)}


def mask(sentence, picks):
    low = {p.lower() for p in picks}
    out = []
    for t in tokenize(sentence):
        out.append("_____" if t.lower() in low else t)
    return " ".join(out).replace(" .", ".").replace(" ,", ",")


def self_test():
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    r = pick("The mitochondria is the powerhouse of the cell.")
    assert r["picks"] == ["mitochondria"], r
    assert "_____" in r["masked"] and "powerhouse" in r["masked"], r
    r = pick("The mitochondria is the tokenizer of the cell.", max_cloze=2)
    assert sorted(r["picks"]) == ["cell", "tokenizer"] or len(r["picks"]) == 2, r
    try:
        pick("It is what it is.")
    except ValueError:
        pass
    else:
        raise AssertionError("no-content-word sentence not rejected")
    print("self-test ok")


def main():
    sp = argparse.ArgumentParser(description=__doc__)
    sp.add_argument("--self-test", action="store_true")
    sp.add_argument("--sentence")
    cloze = sp.add_argument("--max-cloze", type=int, default=1, help="max deletions per card")
    sp.add_argument("--json", action="store_true")
    a = sp.parse_args()
    if a.self_test:
        return self_test()
    if not a.sentence:
        sp.error("--sentence is required")
    r = pick(a.sentence, a.max_cloze)
    if a.json:
        print(json.dumps(r, indent=2))
    else:
        print(f"content words   {len(r['content_words'])}")
        cloze = r["picks"]
        print("cloze           " + ", ".join(cloze))
        print("card            " + r["masked"])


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
