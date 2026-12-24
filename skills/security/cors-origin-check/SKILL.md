---
name: cors-origin-check
description: Use when reviewing a response's CORS headers for wildcard, reflected-origin or credentialed misconfigurations.
---

# CORS Origin Check

Takes the `Access-Control-*` headers a server actually returned for one origin
and lists what they permit. It is a header review, not a scanner: it does not
send requests or test preflight caching.

## When to use

- Auditing an API's CORS posture from a burp/curl capture.
- Checking whether a fix (allowlist instead of `*`) landed.

## Inputs

- `--origin` the `Origin` request header you sent.
- `--acao` the `Access-Control-Allow-Origin` response header (`""` if absent).
- `--acac` `Access-Control-Allow-Credentials`, `--acam` `...-Methods`,
  `--acah` `...-Headers` as returned.
- `--method` the request method (default GET) and `--request-headers` any
  custom headers you sent.
- Optional `--json`.

Capture them with:

```bash
curl -sI -H "Origin: https://evil.example" https://api.example/me
```

## Steps

1. Send a request with a foreign `Origin` and capture the response headers.
2. Run `python3 scripts/cors_check.py` with the header values.
3. Fix every `high`: drop credentials with `*`, or replace `*` with an
   allowlist. Treat `medium` (reflected origin, `null`, `*` in methods or
   headers) as a finding to verify against the server config.
4. Re-capture and re-run until only `info` remains.

## Expected output

Whether the origin is allowed and a severity-tagged list of findings.

## Worked example

```bash
$ python3 scripts/cors_check.py --origin https://evil.example --acao "*" --acac true --method DELETE
origin            https://evil.example
allowed           yes
  [high  ] ACAO * with credentials: browsers reject, but fix the config
  [info  ] credentialed DELETE allowed: confirm CSRF protection
```

Wildcard with credentials on a state-changing method: browsers block the
credentialed read, but the config is wrong and a later change (dropping
`credentials`) opens it up. Use an explicit allowlist.

## Failure cases

- **Preflight not captured**: the browser may send `OPTIONS` first; review the
  preflight response headers, not just the actual `DELETE` response.
- **Origin reflection behind a proxy**: a CDN may overwrite `ACAO`; test the
  origin server directly as well.

## Verify

`python3 scripts/cors_check.py --self-test` prints `self-test ok`.
