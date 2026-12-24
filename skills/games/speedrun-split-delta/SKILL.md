---
name: speedrun-split-delta
description: Use when a speedrun's split times need comparing against a personal best, segment by segment.
---

# Speedrun Split Delta

Compares each split in a run against the same split in a personal-best CSV and
prints per-split deltas, cumulative delta, and a gold/lost marker. It reads plain
timestamps from a CSV — it does not read LiveSplit `.lss` files, video, or game
memory.

## When to use

- Post-run review: which segments gained time and which lost it.
- Checking whether a new route actually beats the old PB on each split.
- Building a split table for a run submission or a YouTube description.
- Comparing two runners' splits over the same game sections.

Not for: frame-accurate verification, RTA vs IGT conversion, or reading LiveSplit
files (export them to CSV with `split, pb, run` columns first).

## Inputs

- CSV with header `split,pb,run`.
- Times as `MM:SS.mmm` or `HH:MM:SS.mmm`; bare seconds are also accepted.
- Optional `--json`.

## Steps

1. Export splits to CSV, ordered as they occur in the run, one row per segment.
2. Run the script. Deltas are `run - pb` for the segment, so negative is faster.
3. Read the `medal` column: `gold` (faster than PB), `even`, `lost`.
4. The bottom `total` row is the sum of segment times, not the PB's own total;
   if your PB total differs (menu time, load differences), treat it separately.
5. `--json` gives `cumulative` per split for graphing the run's shape.
6. Exit code is 1 when the run is slower than PB — useful in a script that stops
   on a non-PB.

## Expected output

Fixed-width table with split name, PB, run, signed delta, medal, plus a `total`
row and a `golds N, lost N` summary. Exit code 0 if the overall delta is ≤ 0,
1 if slower.

## Worked example

```bash
$ python3 scripts/split_delta.py examples/splits.csv
Split comparison (examples/splits.csv)
split                   pb         run       delta  medal
Boss 1           01:12.400   01:10.900  -00:01.500  gold
Boss 2           02:45.000   02:47.300  +00:02.300  lost
Boss 3           04:01.250   03:59.800  -00:01.450  gold
Final            05:30.000   05:33.450  +00:03.450  lost
total             13:28.650   13:31.450  +00:02.800
golds 2, lost 2
```

Two segments gained (Boss 1, Boss 3) but Boss 2 and the final lost more, so the
run finished 2.8 s behind PB. Exit code 1.

## Failure cases

- **Missing or extra header columns**: the script looks up `split`, `pb`, `run`
  by name and raises `KeyError` if any is absent — fix the header.
- **Times over 1 hour** must use `H:MM:SS.mmm`; two-part `MM:SS.mmm` is read as
  minutes:seconds, so `90:00.000` works, `1:30:00` would be read as 1h30m.
- **Blank or malformed time** raises `ValueError` on that row.
- **PB total mismatch**: the printed total is the sum of listed splits; if your
  PB includes an unlisted segment, add a row or the total delta is misleading.
- **Segment ordering and retries**: rows are compared by row order, not name; a
  missing segment shifts nothing but changes the summed total.

## Verify

```bash
python3 scripts/split_delta.py --self-test
```

The self-test checks a 1.5 s gain (gold), a 2.25 s loss (`+00:02.250`, lost),
the 0.75 s overall delta, 4 gold/lost tallies, `1:02:03.500` = 3723.5 s, and
negative formatting.
