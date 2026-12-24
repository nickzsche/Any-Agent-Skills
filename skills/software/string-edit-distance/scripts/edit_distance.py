#!/usr/bin/env python3
"""Compute the Levenshtein edit script between two strings and a similarity ratio.

Usage:
  python3 edit_distance.py "kitten" "sitting" [--show-script]
  python3 edit_distance.py --self-test

Exit 0 on success.
"""
from __future__ import annotations

import argparse


def script(a: str, b: str) -> tuple[int, list[str]]:
    dp = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i in range(len(a) + 1):
        dp[i][0] = i
    for j in range(len(b) + 1):
        dp[0][j] = j
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            dp[i][j] = min(dp[i - 1][j] + 1, dp[i][j - 1] + 1, dp[i - 1][j - 1] + cost)
    ops, i, j = [], len(a), len(b)
    while i or j:
        if i and j and dp[i][j] == dp[i - 1][j - 1] + (0 if a[i - 1] == b[j - 1] else 1):
            if a[i - 1] != b[j - 1]:
                ops.append(f"substitute '{a[i - 1]}' -> '{b[j - 1]}' at {i - 1}")
            i, j = i - 1, j - 1
        elif i and dp[i][j] == dp[i - 1][j] + 1:
            ops.append(f"delete '{a[i - 1]}' at {i - 1}")
            i -= 1
        else:
            ops.append(f"insert '{b[j - 1]}' at {i}")
            j -= 1
    return dp[-1][-1], ops[::-1]


def similarity(a: str, b: str) -> float:
    if not a and not b:
        return 1.0
    return 1 - script(a, b)[0] / max(len(a), len(b))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("a", nargs="?")
    ap.add_argument("b", nargs="?")
    ap.add_argument("--show-script", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if a.self_test:
        d, ops = script("kitten", "sitting")
        assert d == 3 and ops == ["substitute 'k' -> 's' at 0", "substitute 'e' -> 'i' at 4", "insert 'g' at 6"]
        assert script("flaw", "lawn")[0] == 2 and script("", "abc")[0] == 3 and script("abc", "")[0] == 3
        assert similarity("kitten", "sitting") == 1 - 3 / 7
        assert similarity("", "") == 1.0 and similarity("abc", "abc") == 1.0
        print("edit_distance: self-test passed")
        return 0
    if a.a is None or a.b is None:
        ap.error("two strings are required")
    d, ops = script(a.a, a.b)
    print(f"Edit distance: {d}")
    print(f"Similarity:    {similarity(a.a, a.b) * 100:.1f}%")
    if a.show_script:
        print("Script:")
        for op in ops:
            print(f"  {op}")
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
