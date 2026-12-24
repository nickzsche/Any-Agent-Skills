---
name: dns-ttl-rollover
description: Use when planning a DNS record change and needing the lower-TTL wait before cutover.
---

# DNS TTL Rollover

Works out the four timestamps for a safe DNS change: lower the TTL, wait for
the old TTL to expire from every resolver, change the record, then restore
the TTL. It does not query live DNS or verify propagation — run those checks
yourself with `dig` against several resolvers.

## When to use

- Migrating a hostname to a new IP without a long outage for clients that
  cached the old answer.
- Switching mail or CDN providers where the old record has a 24 h TTL.
- Deciding whether a maintenance window is early enough to start lowering
  TTLs.

Not for: emergency cutovers (too late — you must wait or accept stale
answers), DNSSEC key rollovers, or authoritative-server migration (zone
transfer is a separate concern).

## Inputs

- `--current-ttl` TTL currently published, in seconds.
- `--target-ttl` short TTL to publish during the switch, in seconds.
- `--cutover-in` desired time from now to the record change, e.g. `48h`,
  `2d`, `90m`, `600s`.
- `--now` optional ISO start time; default is the current time.
- Optional `--json`.

## Steps

1. Confirm the current TTL with `dig example.com` (the number in the answer
   section, not the SOA minimum).
2. Pick a target TTL low enough for fast fallback (60–300 s) and run the
   script with the planned cutover.
3. At step 1's time, lower the TTL on the record to `--target-ttl` and wait
   until step 2's time before touching the value.
4. Change the record at step 3's time; raise the TTL back at step 4's time.
5. Verify from multiple resolvers; some (browsers, OS stub resolvers) ignore
   TTL and may need a service restart.

## Expected output

Four timestamps with the wait in minutes, and a note when the requested
cutover is too early and was pushed forward.

## Worked example

```bash
$ python3 scripts/ttl_rollover.py --current-ttl 86400 --target-ttl 300 \
      --cutover-in 48h --now 2026-12-24T12:00:00
DNS TTL rollover (old 86400s → 300s)
1. lower TTL to 300s     2026-12-24T12:00
2. old answers expired         2026-12-25T12:00  (wait 1440 min)
3. change record               2026-12-26T12:00
4. restore TTL to 86400s     2026-12-26T12:05
```

With a 24-hour TTL, every resolver forgets the old answer within a day of
lowering the TTL, so the record can change a full day later and be seen
worldwide within five minutes. Asking for a cutover 10 minutes after
lowering a 1-hour TTL is infeasible; the tool pushes it forward to the
earliest safe time.

## Failure cases

- **Target TTL not lower than current** raises `ValueError`; raising the TTL
  needs no wait, so there is nothing to plan.
- **Bad duration string** (`soon`, `1.5h`) raises `ValueError`.
- **Cutover earlier than the old-TTL expiry** is pushed forward and flagged
  in the output as infeasible.
- **Resolvers that ignore TTL** (browsers with their own cache, some OS
  stub resolvers) can serve the old answer beyond step 2; this tool cannot
  see them.

## Verify

```bash
python3 scripts/ttl_rollover.py --self-test
```

Checks the 86400→300 s plan with a 48 h cutover, an infeasible early
cutover pushed forward, duration parsing for s/m/h/d, and rejection of
invalid TTLs and durations.
