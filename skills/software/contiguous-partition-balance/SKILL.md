---
name: contiguous-partition-balance
description: Use when ordered items must be split into k adjacent groups with sums as equal as possible, such as work batches or chapters.
---

# Contiguous Partition Balance

Finds the split of an ordered list into `k` adjacent groups that minimises the
difference between the largest and smallest group sum. It does not reorder
items and does not handle per-item costs — only one integer weight per item.

## When to use

- Dividing a sprint backlog (ordered by priority) among k people.
- Splitting a book into k chapters of near-equal page counts.
- Cutting a long video into k equal-length segments at scene boundaries.

Not for: unordered assignment (sort first, then it becomes contiguous) or
more than ~20 items — the search is exhaustive.

## Inputs

- `--k` number of groups.
- One or more integer weights, in order.
- Optional `--json`.

## Steps

1. List the item weights in their fixed order.
2. Run the script with `--k`.
3. Read the `part N` lines for the group boundaries; `spread` is the imbalance.
4. If the spread is larger than you can accept, reduce `k` or merge tiny items.

## Expected output

One line per group with its items and sum, then the spread (max sum − min sum).

## Worked example

```bash
$ python3 scripts/partition.py --k 3 4 7 2 9 5 8
part 1: [4, 7] = 11
part 2: [2, 9] = 11
part 3: [5, 8] = 13
spread 2
```

Six items split into three pairs of 11, 11 and 13 — the best any adjacent split
can do; moving the 5 into the middle group would give 11, 16, 10.

## Failure cases

- **k ≤ 0 or k > item count** raises `ValueError`.
- **Exhaustive search** over `C(n−1, k−1)` cuts is slow beyond ~25 items; for
  larger inputs use a greedy or DP approach.
- **Negative weights** are allowed but make "balance" ambiguous; the result is
  still the minimum-spread split.
- **Ties**: the first split with the minimum spread is reported; other equally
  good splits exist.

## Verify

```bash
python3 scripts/partition.py --self-test
```

Checks the worked example, a seven-item split, a single-group case, k equal to
item count, and rejection of k larger than the item count.
