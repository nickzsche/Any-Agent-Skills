---
name: rate-limit-token-bucket
description: Use when sizing or debugging a token-bucket rate limiter and you need to know which requests get delayed and for how long.
---

# Rate-limit Token Bucket

Simulates a token bucket (capacity = burst, refill = rate) against a list of
request arrival times and reports, per request, whether it passes immediately
or how long it must wait. It does not pick the rate for you or touch a live
API — feed it the limits the service documents.

## When to use

- Choosing `rate` and `burst` so a known traffic pattern is not throttled.
- Reproducing "why was request N rate-limited?" from client-side timestamps.
- Estimating added latency when a batch job hits a fixed-quota API.

## Inputs

- `--rate`: tokens refilled per second.
- `--burst`: bucket capacity (largest allowed instantaneous spike).
- `--at`: request arrival times in seconds, repeatable, any order.
- Optional `--json` for machine-readable output.

## Steps

1. Read the service's limit header or docs: "N requests per X seconds" gives
   `rate = N / X`; the per-window quota is usually the `burst`.
2. Collect arrival times of the real or planned requests, in seconds from the
   first one.
3. Run `python3 scripts/token_bucket.py --rate R --burst B --at t1 --at t2 ...`.
4. If several requests show DELAY, either raise `--burst` (if the service allows
   spikes) or space the senders out by the reported wait before each request.
5. Re-run with the adjusted numbers until no request waits (or only the ones
   you accept).

## Expected output

A table with one row per request: arrival, seconds to wait, the instant it is
allowed, and ALLOW/DELAY, followed by a summary line with the count of delayed
requests and the maximum wait.

## Worked example

```bash
$ python3 scripts/token_bucket.py --rate 5 --burst 3 --at 0 --at 0 --at 0 --at 0 --at 0.5
  arrival   wait   allowed_at   result
     0.00   0.00         0.00   ALLOW
     0.00   0.00         0.00   ALLOW
     0.00   0.00         0.00   ALLOW
     0.00   0.20         0.20   DELAY
     0.50   0.00         0.50   ALLOW
5 requests, 1 delayed, max wait 0.20s
```

Burst 3 admits the first three; the fourth waits one token (1 / 5 = 0.2 s).
By 0.5 s the bucket has refilled enough for the last request.

## Failure cases

- **Arrival times are wall-clock or unordered**: sort them first (the script
  sorts, but mixed units — ms and s — still produce nonsense waits). Normalize
  everything to seconds from the first request.
- **Service uses a fixed window, not a bucket**: delays cluster at window
  edges rather than spreading evenly; this model will under-predict waits right
  after a window resets.

## Verify

`python3 scripts/token_bucket.py --self-test` prints `token_bucket: self-test passed`.
