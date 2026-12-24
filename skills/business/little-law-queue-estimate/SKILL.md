---
name: little-law-queue-estimate
description: Use when a queue's arrival rate, concurrency or wait time is unknown and the other two are measured.
---

# Little's Law Queue Estimate

Solves L = λ · W for a stable system: work-in-progress equals arrival rate times
time in system. Give any two of arrival rate (λ), items in the system (L) and
average wait (W); the third is derived. It does not model utilisation,
variability, priority queues or service-time distributions — it is an
identity for long-run averages of a stable system, not a simulation.

## When to use

- Support desk: 12 tickets/hour arrive and sit 25 minutes on average → how
  many are open right now?
- CI pipeline: 5 builds in flight, 25 min average → what throughput is that?
- Clinic or queue with a target wait: how many chairs does the waiting room
  need at a given arrival rate?

Not for: unstable systems (arrival rate > service rate, queue grows forever),
bursty single-hour windows, or predicting percentile waits.

## Inputs

- `--arrival-per-hour` λ.
- `--in-system` L, the average number concurrently open/in flight.
- `--wait-minutes` W, average time from entry to completion.
- Optional `--json`.

Exactly two of the three must be given.

## Steps

1. Measure two of the three quantities over a long enough window that the
   system looks stable (at least several hours for a support desk).
2. Run the script with those two; the missing one is computed.
3. Sanity-check: if derived L is not an integer-ish average or wait times
   swing wildly, the system is not stable and the number is not meaningful.
4. Use the result for capacity planning (seats, parallel runners), not for
   individual-case predictions.

## Expected output

The three quantities in consistent units: arrivals per hour, items in
system, minutes of wait.

## Worked example

```bash
$ python3 scripts/little_law.py --arrival-per-hour 12 --wait-minutes 25
Little's Law  L = λ · W
arrival rate λ   12.00 / hour
in system L      5.0
time in system W 25.0 minutes
```

A desk getting 12 tickets an hour with a 25-minute average resolution holds
about 5 open tickets at any time. Halving the wait to 12.5 minutes halves
the open backlog without changing arrival rate — that is the lever the law
exposes.

## Failure cases

- **Giving all three or only one value** raises `ValueError`; the tool needs
  exactly two.
- **Unstable system** (λ > service rate): the law still computes a number,
  but L grows without bound in reality and any single-hour measurement
  undercounts.
- **Mixing units**: `--wait-minutes` is minutes, `--arrival-per-hour` is per
  hour. Passing seconds or per-day rates silently gives a wrong L.
- **Averaging over too short a window** during a burst inflates L and W
  together and suggests a capacity problem that does not persist.

## Verify

```bash
python3 scripts/little_law.py --self-test
```

Checks λ·W→L (12/h × 25 min = 5), L/W→λ, λ·W→W inversions, and rejection of
invalid argument combinations.
