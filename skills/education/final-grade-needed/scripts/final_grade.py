#!/usr/bin/env python3
"""Score needed on a remaining assignment (e.g. the final exam) to reach a target course grade.

Usage:
  python3 final_grade.py --current 78 --remaining-weight 40 --target 80 --target 90
  python3 final_grade.py --current 78 --remaining-weight 40 --target 90 --json
  python3 final_grade.py --self-test

--current is the weighted percentage earned so far; --remaining-weight is the
percent of the course grade still ungraded. Exit 0 on success, 2 on invalid inputs.
"""
from __future__ import annotations

import argparse
import json
import sys


def needed(current: float, remaining_weight: float, target: float) -> float:
    """Minimum percent score on the remaining work to end at `target` overall."""
    if not 0 <= current <= 100:
        raise ValueError("current grade must be between 0 and 100")
    if not 0 < remaining_weight <= 100:
        raise ValueError("remaining weight must be in (0, 100]")
    if not 0 <= target <= 100:
        raise ValueError("target must be between 0 and 100")
    return (target * 100 - current * (100 - remaining_weight)) / remaining_weight


def classify(score: float) -> str:
    if score > 100:
        return "IMPOSSIBLE"
    if score <= 0:
        return "ALREADY SECURE"
    return "POSSIBLE"


def compute(current: float, weight: float, targets: list[float]) -> list[dict]:
    rows = []
    for t in targets:
        s = needed(current, weight, t)
        rows.append({"target": t, "needed": round(s, 1), "status": classify(s)})
    return rows


def render(rows: list[dict]) -> str:
    lines = ["  target   needed   status"]
    for r in rows:
        shown = f"{min(r['needed'], 100):6.1f}%" if r["status"] != "ALREADY SECURE" else "   0.0%"
        lines.append(f"  {r['target']:6.0f}%  {shown}   {r['status']}")
    return "\n".join(lines)


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    # 78 over 60% of the course, final worth 40%: 80 overall needs (8000 - 4680) / 40 = 83
    assert abs(needed(78, 40, 80) - 83) < 1e-9
    assert needed(78, 40, 90) > 100
    assert needed(95, 30, 60) < 0  # even a 0 on the rest keeps the course above 60
    rows = compute(78, 40, [80, 90])
    assert [r["status"] for r in rows] == ["POSSIBLE", "IMPOSSIBLE"], rows
    # perfect final caps the course grade
    assert abs((78 * 60 + 100 * 40) / 100 - 86.8) < 1e-9
    for bad in (lambda: needed(120, 40, 80), lambda: needed(78, 0, 80), lambda: needed(78, 40, 101)):
        try:
            bad()
        except ValueError:
            pass
        else:
            raise AssertionError("expected ValueError")
    print("final_grade: self-test passed")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--current", type=float, help="weighted percent earned so far")
    ap.add_argument("--remaining-weight", type=float, help="percent of the grade still ungraded")
    ap.add_argument("--target", type=float, action="append", default=[], help="desired overall grade (repeatable)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if a.current is None or not a.remaining_weight or not a.target:
        ap.error("--current, --remaining-weight and at least one --target are required")
    try:
        rows = compute(a.current, a.remaining_weight, a.target)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(json.dumps(rows, indent=2) if a.json else render(rows))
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
