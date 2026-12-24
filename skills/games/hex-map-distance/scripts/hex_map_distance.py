#!/usr/bin/env python3
"""Hex-grid (axial) distance and shortest path around blocked hexes.

Usage:
  python3 hex_map_distance.py --from 0,0 --to 3,-2
  python3 hex_map_distance.py --from 0,0 --to 4,0 --blocked 1,0 --blocked 2,-1
  python3 hex_map_distance.py --self-test

Coordinates are axial (q,r). Exit 0 on success, 1 when no path exists, 2 on bad input.
"""
from __future__ import annotations

import argparse
import sys
from collections import deque

NEIGHBORS = [(1, 0), (1, -1), (0, -1), (-1, 0), (-1, 1), (0, 1)]


def parse_hex(s: str) -> tuple[int, int]:
    parts = s.split(",")
    if len(parts) != 2:
        raise ValueError(f"not a hex coordinate: {s!r} (expected q,r)")
    return int(parts[0]), int(parts[1])


def hex_distance(a: tuple[int, int], b: tuple[int, int]) -> int:
    dq = a[0] - b[0]
    dr = a[1] - b[1]
    return (abs(dq) + abs(dq + dr) + abs(dr)) // 2


def shortest_path(start: tuple[int, int], goal: tuple[int, int],
                  blocked: set[tuple[int, int]], max_range: int) -> list[tuple[int, int]] | None:
    if start in blocked or goal in blocked:
        return None
    if start == goal:
        return [start]
    prev: dict[tuple[int, int], tuple[int, int] | None] = {start: None}
    q = deque([start])
    while q:
        cur = q.popleft()
        for dq, dr in NEIGHBORS:
            nxt = (cur[0] + dq, cur[1] + dr)
            if nxt in prev or nxt in blocked:
                continue
            if hex_distance(start, nxt) > max_range:
                continue
            prev[nxt] = cur
            if nxt == goal:
                path = [goal]
                node = cur
                while node is not None:
                    path.append(node)
                    node = prev[node]
                return list(reversed(path))
            q.append(nxt)
    return None


def analyze(start: tuple[int, int], goal: tuple[int, int],
            blocked: set[tuple[int, int]], max_range: int | None = None) -> dict:
    direct = hex_distance(start, goal)
    limit = max_range if max_range is not None else max(50, direct * 4)
    path = shortest_path(start, goal, blocked, limit)
    return {
        "direct": direct, "path": path,
        "steps": (len(path) - 1) if path else None,
        "detour": (len(path) - 1 - direct) if path else None,
        "max_range": limit,
    }


def render(res: dict, start: tuple[int, int], goal: tuple[int, int]) -> str:
    lines = [f"Hex distance {start[0]},{start[1]} -> {goal[0]},{goal[1]}: {res['direct']} hex(es)"]
    if res["path"] is None:
        lines.append("No path found within range (goal or start blocked, or cut off).")
    else:
        route = " -> ".join(f"{q},{r}" for q, r in res["path"])
        lines.append(f"Shortest path ({res['steps']} moves, detour +{res['detour']}): {route}")
    return "\n".join(lines)


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    assert hex_distance((0, 0), (3, -2)) == 3
    assert hex_distance((0, 0), (0, 0)) == 0
    assert hex_distance((2, 1), (-1, 0)) == 4
    assert hex_distance((0, 0), (1, -1)) == 1
    # Symmetry and unit neighbor distances
    assert hex_distance((4, -2), (0, 0)) == 4
    for dq, dr in NEIGHBORS:
        assert hex_distance((0, 0), (dq, dr)) == 1
    # Direct route with no obstacles
    r = analyze((0, 0), (3, -2), set())
    assert r["direct"] == 3 and r["steps"] == 3 and r["detour"] == 0
    assert r["path"][0] == (0, 0) and r["path"][-1] == (3, -2)
    assert all(hex_distance(a, b) == 1 for a, b in zip(r["path"], r["path"][1:]))
    # Blocking the natural corridor forces a detour
    det = analyze((0, 0), (3, -2), {(1, -1), (2, -1)})
    assert det["steps"] > det["direct"] and det["detour"] >= 1
    # Blocking the goal gives no path
    assert analyze((0, 0), (1, 0), {(1, 0)})["path"] is None
    # max_range smaller than the direct distance also yields no path
    assert analyze((0, 0), (5, 0), set(), max_range=2)["path"] is None
    # Same start and goal
    run = analyze((1, 1), (1, 1), set())
    assert run["steps"] == 0 and run["path"] == [(1, 1)]
    out = render(det, (0, 0), (3, -2))
    assert "Shortest path" in out and "detour +" in out
    assert "No path found" in render(analyze((0, 0), (1, 0), {(1, 0)}), (0, 0), (1, 0))
    try:
        parse_hex("1;2")
        raise AssertionError("bad coordinate should raise")
    except ValueError:
        pass
    print("self-test ok")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--from", dest="start", help="start hex q,r")
    ap.add_argument("--to", dest="goal", help="goal hex q,r")
    ap.add_argument("--blocked", action="append", default=[], help="blocked hex q,r (repeatable)")
    ap.add_argument("--max-range", type=int, default=None,
                    help="search radius from start in hexes (default: max(50, 4*distance))")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        self_test()
        return 0
    if not args.start or not args.goal:
        ap.error("--from and --to are required (or --self-test)")
    try:
        start, goal = parse_hex(args.start), parse_hex(args.goal)
        blocked = {parse_hex(b) for b in args.blocked}
        res = analyze(start, goal, blocked, args.max_range)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(render(res, start, goal))
    return 0 if res["path"] is not None else 1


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
