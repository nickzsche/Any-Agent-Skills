---
name: http-cache-freshness
description: Use when deciding whether a cached HTTP response is still fresh or how long it can be served stale given Cache-Control and Age headers.
---

# HTTP Cache Freshness

Combines `max-age`, `Age`, `stale-while-revalidate` and `stale-if-error` into
one verdict: FRESH, SERVE_STALE_WHILE_REVALIDATING, STALE_IF_ERROR or STALE,
with the seconds each state lasts. It only evaluates RFC 9111 freshness from
the headers you feed it — it does not read the network or resolve `Vary`,
`ETag` or `no-store`.

## When to use

- "Why did the CDN serve a 5-second-old object as stale?"
- Choosing `max-age` + `stale-while-revalidate` so a slow origin is shielded
  during deploys without serving data older than N seconds.
- Explaining to a frontend why a `fetch` returned yesterday's JSON.

## Inputs

- `--max-age`: `max-age` or `s-maxage` value in seconds.
- `--age`: `Age` response header (0 if absent).
- `--swr`: `stale-while-revalidate` seconds (omit if absent).
- `--sie`: `stale-if-error` seconds (omit if absent).
- Optional `--json`.

## Steps

1. Capture the response's `Cache-Control` and `Age` headers (browser DevTools →
   Network → Headers, or `curl -sI`).
2. Map the directives to flags; `s-maxage` overrides `max-age` for shared
   caches — use the one for the cache you are asking about.
3. Run `python3 scripts/cache_freshness.py --max-age M --age A --swr S --sie E`.
4. If `state` is STALE and that is unwanted, raise `max-age`, add
   `stale-while-revalidate`, or check why `Age` is so high (long origin
   `Date` skew or a cache in front of yours).

## Expected output

The response age, seconds it stays fresh, seconds it remains usable under
stale directives, and the resulting state.

## Worked example

```bash
$ python3 scripts/cache_freshness.py --max-age 60 --age 70 --swr 30 --sie 300
age           70s
fresh_for     0s
usable_for    20s
state         SERVE_STALE_WHILE_REVALIDATING
```

The object went stale after 60 s. `swr=30` lets caches serve it until age 90
(20 s left) while revalidating in the background; after that it is only usable
if the origin fails, until age 360.

## Failure cases

- **`Age` larger than expected**: an upstream cache already aged the object;
  freshness is counted from the origin's generation, not from your hit.
- **`no-store` / `no-cache` present**: this tool ignores them — the response
  must not be reused at all regardless of the computed state.

## Verify

`python3 scripts/cache_freshness.py --self-test` prints `cache_freshness: self-test passed`.
