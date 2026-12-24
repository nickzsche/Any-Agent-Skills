#!/usr/bin/env python3
"""Readability metrics: Flesch reading ease and Flesch-Kincaid grade.

Usage:
  python3 readability.py draft.md [--json]
  python3 readability.py --self-test
"""
from __future__ import annotations

import argparse
import json
import math
import re

SENT_SPLIT = re.compile(r"[.!?]+(?:\s|$)")
WORD_RE = re.compile(r"[A-Za-z0-9']+")


def syllables(word: str) -> int:
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return 0
    if len(w) <= 3:
        return 1
    w = re.sub(r"(?:[^laeiouy]es|ed|[^laeiouy]e)$", "", w)
    w = re.sub(r"^y", "", w)
    groups = re.findall(r"[aeiouy]+", w)
    return max(1, len(groups))


def strip_markdown(text: str) -> str:
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"^#{1,6}\s*", "", text, flags=re.M)
    text = re.sub(r"[*_`>\[\]()#-]", " ", text)
    return text


def metrics(text: str) -> dict:
    clean = strip_markdown(text)
    sentences = [s for s in SENT_SPLIT.split(clean) if WORD_RE.search(s)]
    words = WORD_RE.findall(clean)
    n_sent = max(1, len(sentences))
    n_words = max(1, len(words))
    n_syl = sum(syllables(w) for w in words) or 1
    wps = n_words / n_sent
    spw = n_syl / n_words
    flesch = 206.835 - 1.015 * wps - 84.6 * spw
    grade = 0.39 * wps + 11.8 * spw - 15.59
    return {
        "words": len(words),
        "sentences": len(sentences),
        "syllables": n_syl,
        "words_per_sentence": round(wps, 1),
        "syllables_per_word": round(spw, 2),
        "flesch_reading_ease": round(flesch, 1),
        "flesch_kincaid_grade": round(grade, 1),
        "long_sentences": sum(1 for s in sentences if len(WORD_RE.findall(s)) > 25),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("path", nargs="?")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if a.self_test:
        assert syllables("cat") == 1 and syllables("readability") == 5, syllables("readability")
        assert syllables("sentence") == 2, syllables("sentence")
        m = metrics("The cat sat. The dog ran fast. This sentence is a little longer than the others.")
        assert m["sentences"] == 3 and m["words"] == 16, m
        assert 90 < m["flesch_reading_ease"] < 120, m
        bad = metrics("Notwithstanding the aforementioned considerations, implementation complexity escalates exponentially.")
        assert bad["flesch_kincaid_grade"] > m["flesch_kincaid_grade"]
        print("self-test ok")
        return 0

    if not a.path:
        ap.error("path is required")
    m = metrics(open(a.path, encoding="utf-8").read())
    if a.json:
        print(json.dumps(m, indent=2))
    else:
        print(f"Readability: {a.path}")
        print(f"words             {m['words']}")
        print(f"sentences         {m['sentences']}")
        print(f"words/sentence    {m['words_per_sentence']}")
        print(f"syllables/word    {m['syllables_per_word']}")
        print(f"reading ease      {m['flesch_reading_ease']} (0 hard .. 100 easy)")
        print(f"grade level       {m['flesch_kincaid_grade']} (US school grade)")
        print(f"long sentences    {m['long_sentences']} (>25 words)")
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
