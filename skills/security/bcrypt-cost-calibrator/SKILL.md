---
name: bcrypt-cost-calibrator
description: Use when choosing or re-tuning the bcrypt work factor so login hashing takes a target time on your hardware now and in a few years.
---

# Bcrypt Cost Calibrator

From one measured `(cost, hash time)` pair on your hardware, finds the largest
work factor that stays under a target hash time, and optionally projects that
target forward assuming hardware gets faster. It does not hash anything; it
only picks the number. Each cost step doubles the work.

## When to use

- Setting `bcrypt` cost for a new app so login takes ~250 ms.
- Annual check: is the cost still hitting the target on current CPUs?
- Deciding whether a cost of 15 is overkill for a 2-core API box.

## Inputs

- `--cost` and `--ms`: measure once (e.g. Python `bcrypt`,
  `time bcrypt.hashpw(b"x", bcrypt.gensalt(12))`, take the median of 5).
- `--target-ms`: desired hash time (100–500 ms is typical for logins).
- `--years`: optional; re-targets for hardware N years from now assuming
  speed doubles every `--doubling` years (default 2).

## Steps

1. Measure the current cost on the production-class machine, not a laptop.
2. Run `python3 scripts/bcrypt_cost.py --cost 12 --ms 180 --target-ms 250`.
3. Raise the cost in config to the recommended value and re-measure; hash
   time must land at or below the target.
4. Existing hashes stay valid at their old cost — rehash on next successful
   login when `hash.cost < current_cost` (bcrypt's `$2b$NN$` prefix carries it).
5. Re-run with `--years 3` when planning; if the recommended cost changes,
   schedule the bump.

## Expected output

The recommended cost, the hash time at that cost, the time at one step higher,
and the projection basis if `--years` was given.

## Worked example

```bash
$ python3 scripts/bcrypt_cost.py --cost 12 --ms 180 --target-ms 250
recommended_cost   12
hash_time          180.0 ms  (target 250 ms)
cost_13_time       360.0 ms

$ python3 scripts/bcrypt_cost.py --cost 12 --ms 180 --target-ms 250 --years 3
recommended_cost   13
hash_time          127.3 ms  (target 250 ms)
cost_14_time       254.6 ms
projection         hardware 3 years out, 2-year doubling
```

Cost 12 takes 180 ms; cost 13 would take 360 ms, over the 250 ms target, so 12
is the pick today. Three years out (≈2.8× faster) 180 ms becomes ~64 ms, so
cost 13 fits then — the second block shows the cost to move to.

## Failure cases

- **Hash time exceeds target after bumping**: the API box is slower than the
  machine you measured on; re-measure there and step down.
- **Login throughput collapses**: a 250 ms hash × 50 concurrent logins pins
  12+ cores; queue logins or lower the target — do not lower the cost
  silently below the agreed floor.

## Verify

`python3 scripts/bcrypt_cost.py --self-test` prints `bcrypt_cost: self-test passed`.
