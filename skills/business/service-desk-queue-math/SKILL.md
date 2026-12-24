---
name: service-desk-queue-math
description: Use when sizing a support desk or checkout lane count from arrival and service rates.
---

# Service Desk Queue Math

M/M/c queue formulas (Poisson arrivals, exponential service time, one shared
queue): utilisation, probability of waiting, expected wait, expected time in
system and expected queue length for a given number of servers. It answers
"how many agents do we need?" and "what happens if traffic doubles?". It does
not model priority queues, abandonment, scheduled arrivals or non-random
service times.

## When to use

- Help desk, call center, support chat, checkout lanes, ticket triage.
- Comparing 2 vs 3 servers for an expected arrival rate.
- Sanity-checking a vendor's "add one more agent" recommendation.

Not for: deterministic service times (use M/D/c or simulation), multi-stage
pipelines, or queues with priorities.

## Inputs

- `--servers` number of identical servers (integer ≥ 1).
- `--arrival` mean customers arriving per hour (Poisson rate).
- `--service` mean customers one server completes per hour.
- `--json` for machine-readable output.

All rates must use the same unit (per hour). Convert "one every 6 minutes" to
`10` per hour before running.

## Steps

1. Measure or estimate arrival rate and per-server service rate over the same
   peak window. Use the busiest hour, not the daily average.
2. Run the script for the current server count.
3. Raise `--servers` until `P(wait)` and `wait in queue` are acceptable for
   your target (for example P(wait) < 20 %).
4. Re-run with arrival × 1.5 to see how close the design is to saturation; at
   utilisation above ~85 % waits grow fast and are very sensitive to the rate.

## Expected output

Utilisation, probability that an arrival must wait, mean wait in queue, mean
time in system (wait + service) and mean queue length.

## Worked example

```bash
$ python3 scripts/mm_queue.py --servers 2 --arrival 12 --service 8
M/M/2 queue (rates per hour)
utilization        75.0%
P(wait)            64.3%
wait in queue      9.6 min
time in system     17.1 min
queue length       1.93 customers
```

Two agents each serving one customer every 7.5 minutes against 12 customers
an hour: three out of four arrivals find both agents busy and the average
caller waits nearly ten minutes. That is the number to quote when asking for
a third agent, not the 75 % utilisation.

## Failure cases

- **Offered load ≥ capacity** (`arrival / service >= servers`) raises
  `offered load exceeds capacity; queue never drains` — the queue is unstable
  and no steady-state numbers exist.
- **Daily average instead of peak hour** understates waits badly; a desk that
  is fine on average can have hour-long waits at 10:00.
- **Non-exponential service** (fixed 5-minute slots) makes real waits shorter
  than the M/M/c estimate; treat the output as an upper bound.
- **Abandonment** (people hanging up) shortens the observed queue but hides
  the demand; the formula assumes everyone waits.

## Verify

```bash
python3 scripts/mm_queue.py --self-test
```

Checks the M/M/1 case against the closed form `Wq = ρ/(μ−λ)`, that two
servers beat one, and that overload raises.
