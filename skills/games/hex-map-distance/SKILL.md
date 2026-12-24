---
name: hex-map-distance
description: Use when a tabletop or strategy map uses hexes and you need exact axial-hex distance or the shortest path around blocked hexes.
---

# Hex Map Distance

Counting hexes by eye on a map with obstacles is where movement rules arguments come
from. This computes axial-coordinate hex distance with the cube formula, then runs BFS
to find the shortest legal path around blocked hexes and reports the detour cost.

## When to use

- Checking movement range or attack range on a hex map (tabletop RPG, wargame, 4X).
- Finding the shortest path around walls, water or enemy zones.
- Verifying that a house rule's diagonal counting matches real hex geometry.
- Debugging a hex-grid pathfinder in a game prototype.
- Planning a route where you want the detour cost of an obstacle in hexes.

Not for: square grids (Chebyshev/Manhattan distance), weighted terrain where
different hexes cost different movement (BFS assumes 1 move per hex), or maps
larger than a few tens of thousands of hexes.

## Inputs

- `--from q,r` and `--to q,r` — axial coordinates (q, r), integers.
- `--blocked q,r` — repeatable blocked hex; also accepts a comma-separated list.
- `--max-range N` — optional BFS search radius from start in hexes (default:
  `max(50, 4 × direct distance)`).

Axial neighbor directions are `(+1,0), (+1,-1), (0,-1), (-1,0), (-1,+1), (0,+1)`.
If your map uses offset coordinates (`col,row`), convert to axial first.

## Steps

1. **Convert coordinates** to axial if your tool stores offset hexes (odd-r/even-r
   conversion), otherwise pass them directly.
2. **Run the query**:

   ```bash
   python3 scripts/hex_map_distance.py --from 0,0 --to 4,0 --blocked 1,0 --blocked 2,-1
   ```

3. **Read the two lines**:
   - `Hex distance` — straight-line hex distance with no obstacles.
   - `Shortest path (N moves, detour +D)` — the BFS route as `q,r` list; `D` is how many
     extra moves the obstacles add.
4. **Interpret no-path results**: if the goal or start is blocked, or every route is
   cut off inside `--max-range`, the tool prints `No path found` and exits 1. Raise
   `--max-range` if a long wall might need a wide detour.
5. **Check symmetry** when validating: distance `A→B` must equal `B→A`; if it does not,
   the coordinates are offset rather than axial.

## Expected output

```
Hex distance 0,0 -> 4,0: 4 hex(es)
Shortest path (5 moves, detour +1): 0,0 -> 0,1 -> 1,1 -> 2,1 -> 3,1 -> 4,0
```

Exit status: 0 when a path is found, 1 when none exists, 2 on malformed coordinates
(missing comma, non-integer).

## Worked example

Start `0,0`, goal `4,0`, with `1,0` and `2,-1` blocked:

```bash
$ python3 scripts/hex_map_distance.py --from 0,0 --to 4,0 --blocked 1,0 --blocked 2,-1
Hex distance 0,0 -> 4,0: 4 hex(es)
Shortest path (5 moves, detour +1): 0,0 -> 0,1 -> 1,1 -> 2,1 -> 3,1 -> 4,0
```

The direct 4-hex line is cut at `1,0`, so the route steps one row down (`0,1`) and
returns, costing one extra move. In plain axial distance, `0,0 → 3,-2` is 3 hexes
(`(3 + |1| + 2) / 2`), and blocking the goal hex yields `No path found` with exit 1.

## Failure cases

- **Offset coordinates passed as axial** produce plausible but wrong distances; convert
  first (odd-r: `q = col - (row - (row&1)) / 2`, `r = row`).
- **Blocked list fills the only corridor**: BFS explores only hexes within
  `--max-range` of start; a long wall plus narrow range can report no path even when
  one exists further out — raise `--max-range`.
- **Weighted terrain** (forest costs 2 moves) is not modeled; BFS assumes uniform cost.
- **Blocked start or goal** returns no path immediately (exit 1).
- **Huge maps**: BFS grows with the reachable area inside the radius; thousands of
  hexes are fine, millions are not.
- **Multiple `--blocked` values**: pass `--blocked` once per hex.

## Verify

```bash
python3 scripts/hex_map_distance.py --self-test
```

Asserts the cube-distance formula on several pairs including asymmetric ones, all six
neighbor directions at distance 1, a direct path step count, adjacency of every path
step, detour cost around blocked hexes, no-path on blocked goal and on too-small
`--max-range`, same start/goal, and malformed-coordinate rejection.
