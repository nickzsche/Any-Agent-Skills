---
name: log-volume-forecast
description: Use when sizing disk for log retention from events per second and line size.
---

# Log Volume Forecast

Estimates the storage a log pipeline will consume from its event rate, average
line size and retention window, with an optional compression ratio. It does
not read live metrics or query a storage vendor — it is the arithmetic behind
a disk budget.

## When to use

- Deciding how many GB to reserve for a new service's logs.
- Checking whether a 30-day retention policy fits on the existing volume.
- Estimating savings from switching to compressed object storage.

Not for: per-tenant billing, indexing overhead (add 30–50 % on top for a
search index), or metrics databases with fixed cardinality.

## Inputs

- `--events-per-sec` average rate (events, not bytes).
- `--avg-line-bytes` mean size of one line including the newline.
- `--retention-days` how long raw logs are kept.
- `--compress-ratio` output divides by this (default 1 = uncompressed).
- Optional `--json`.

## Steps

1. Measure the current rate (`wc -l` on a day's log ÷ 86400, or the
   collector's events-per-second metric).
2. Measure average line size (`wc -c` ÷ `wc -l` on the same file).
3. Run the script; the `raw retention` line is the floor for your disk.
4. Add 20–30 % headroom for index files, slow drains and bursts.
5. If the number is too large, reduce retention or enable compression and
   re-run with `--compress-ratio`.

## Expected output

GiB per day, GiB per 30 days, raw GiB for the retention window and, when a
compression ratio is given, the compressed total.

## Worked example

```bash
$ python3 log_volume.py --events-per-sec 1200 --avg-line-bytes 320 --retention-days 30 --compress-ratio 6
Log volume forecast
per day           30.899 GiB
per 30 days       926.97 GiB
raw retention     926.97 GiB  (30 days)
compressed        154.5 GiB  (/6)
```

1200 lines per second at 320 bytes is 30.9 GiB a day. Keep 30 days raw and
you need a terabyte; compressed at 6:1 it fits in 155 GiB.

## Failure cases

- **Bursty traffic**: averages hide peaks. Size for the 95th-percentile rate
  if the volume cannot be extended later.
- **compress-ratio < 1** raises `ValueError` — output cannot be larger than
  input.
- **retention-days 0 or negative** raises `ValueError`.
- **Line size drift**: stack traces and payloads inflate lines over time;
  re-measure after a deployment that changes log format.
- **Replication**: the result is per copy. Mirror to two nodes and it doubles.

## Verify

```bash
python3 scripts/log_volume.py --self-test
```

Checks the 1200 × 320 × 30-day case → 30.899 GiB/day and 926.97 GiB raw,
the compressed total at 6:1 → 154.5 GiB, a zero-rate input, and rejection of
a compression ratio below 1.
