---
name: retry-backoff-schedule
description: Use when designing or reviewing retry logic for an API client, queue consumer or job runner and you need the wait table, worst-case total and expected total delay for an exponential backoff with jitter.
---

# Retry Backoff Schedule

Exponential backoff on paper looks harmless; the worst-case total wait is what pages you
at 3am. This prints every attempt's range and the cumulative worst-case and expected
delays for the four common jitter strategies.

## When to use

- Choosing base, multiplier and max-wait for a new HTTP client or worker.
- Checking that a retrying job cannot exceed a deadline or a request timeout budget.
- Deciding between full, equal and decorrelated jitter for a thundering-herd problem.
- Reviewing someone else's retry config and explaining why it is too slow or too fast.

Not for: token-bucket or rate limiting (that is throughput, not retry timing), and
retry budgets as a fraction of traffic (add that policy on top).

## Inputs

- `--attempts`: total attempts including the first (a schedule with 6 attempts has 5 waits).
- `--base`: first wait in seconds.
- `--multiplier`: growth factor per attempt, must exceed 1.
- `--max-wait`: cap on any single wait.
- `--jitter`: `none`, `full` (0 to w), `equal` (w/2 to w) or `decorrelated` (base to previous × multiplier).

## Steps

1. **Count attempts**, including the first one that already failed; the table has one row
   per retry.
2. **Pick the deadline**: the worst-case total must stay below it with room for the
   request's own latency.
3. **Run**:

   ```bash
   python3 scripts/retry_backoff.py --attempts 6 --base 0.5 --multiplier 2 --max-wait 8 --jitter full
   ```

4. **Compare jitter modes** by rerunning with `--jitter equal` and `decorrelated`; full
   jitter spreads load best but can wait near zero, equal keeps a floor.
5. **Set the timeout** on the caller to at least the worst-case total plus one request.

## Expected output

```
6 attempts, full jitter:
After attempt  Wait range (s)   Expected (s)   Worst total (s)
            1    0.00–0.50           0.25              0.50
            2    0.00–1.00           0.50              1.50
            3    0.00–2.00           1.00              3.50
            4    0.00–4.00           2.00              7.50
            5    0.00–8.00           4.00             15.50
Worst-case total wait: 15.50 s; expected total: 7.75 s
```

Exit status: 0 on success, 2 on invalid inputs (attempts below 1, non-positive base,
multiplier ≤ 1, non-positive max-wait, unknown jitter mode).

## Worked example

A client retries an upstream API up to 6 attempts, base 0.5 s, doubling, capped at 8 s,
full jitter:

```bash
$ python3 scripts/retry_backoff.py --attempts 6 --base 0.5 --multiplier 2 --max-wait 8 --jitter full
6 attempts, full jitter:
After attempt  Wait range (s)   Expected (s)   Worst total (s)
            1    0.00–0.50           0.25              0.50
            2    0.00–1.00           0.50              1.50
            3    0.00–2.00           1.00              3.50
            4    0.00–4.00           2.00              7.50
            5    0.00–8.00           4.00             15.50
Worst-case total wait: 15.50 s; expected total: 7.75 s
```

In the worst case a request hangs 15.5 s in waits alone, so a 10 s request timeout is
incompatible: either set the timeout above ~17 s or drop to 4 attempts (worst case
3.5 s). Without the 8 s cap the fifth wait would be 8 s anyway here; raise `--max-wait`
to see the cap matter at attempt 6.

## Failure cases

- **Deadline shorter than worst-case**: every timeout under load, because the waits are
  counted inside it. Cut attempts or lower `--max-wait`.
- **No jitter**: all clients fail together and retry together. Use at least full jitter.
- **Multiplier ≤ 1**: waits never grow; rejected with exit 2.
- **Retrying non-idempotent calls**: the schedule is fine but a retried POST may double
  the order. Add an idempotency key first.
- **Retrying 4xx**: a 400 will fail identically five times; retry only transient errors.

## Verify

```bash
python3 scripts/retry_backoff.py --self-test
```

Asserts the worked example's wait ceilings 0.5, 1, 2, 4, 8, worst-case total 15.5 and
expected 7.75, an empty table for a single attempt, the decorrelated ranges, and that a
multiplier of 1 raises.
