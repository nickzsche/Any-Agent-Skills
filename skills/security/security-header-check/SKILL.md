---
name: security-header-check
description: Use when reviewing a web app's response headers for missing HSTS, weak CSP, bad CORS or cookie flags. Checks a saved header dump or live URL and prints PASS/WARN/FAIL per header with a summary.
---

# Security Header Check

Most browser-side protection comes from six response headers, and most sites get at
least one wrong. This checks a header dump (or fetches headers from a URL with a HEAD
request) against concrete rules: HSTS lifetime, CSP unsafe directives, nosniff,
framing, referrer policy, CORS with credentials, version banners and cookie flags.

## When to use

- Reviewing a site's security headers before a pentest report or launch.
- A CSP change caused broken scripts or an XSS finding.
- Checking a new API/app endpoint has HSTS and nosniff.
- Comparing staging and production headers.
- Validating headers set by a reverse proxy or CDN rule.

Not for: TLS/certificate checks (use testssl/openssl), cookie contents, authentication
or application logic. Header presence is not proof a policy is correctly scoped.

## Inputs

- A raw header dump file (`Name: value` per line, status line optional) saved from
  `curl -sI https://host > headers.txt`, or
- `--url https://host` to fetch headers live (uses HEAD; some servers require GET).
- Optional `--json` for machine-readable findings.

## Steps

1. **Capture headers**:

   ```bash
   curl -sI https://example.com > headers.txt
   python3 scripts/header_check.py --headers headers.txt
   ```

   Or directly: `python3 scripts/header_check.py --url https://example.com`.

2. **Fix FAIL findings first**:
   - Missing HSTS: add `Strict-Transport-Security: max-age=31536000; includeSubDomains`
     (start with a short max-age if rollback risk matters).
   - CSP missing or has `'unsafe-inline'`/`'unsafe-eval'`: set a `default-src 'self'`
     policy and move inline scripts to files or nonces/hashes.
   - CORS `*` with `Access-Control-Allow-Credentials: true`: invalid and dangerous;
     echo a specific allowed origin instead and verify against an allowlist.
3. **Work through WARNs**:
   - HSTS max-age below 180 days — raise it.
   - `X-Content-Type-Options: nosniff` missing — add it.
   - `X-Frame-Options` wrong/missing without CSP `frame-ancestors` — add
     `frame-ancestors 'none'` (or `'self'`) to CSP.
   - `Referrer-Policy` weak — use `strict-origin-when-cross-origin`.
   - `Server` banner with version — strip or generalize it at the proxy.
   - Cookies missing `Secure`/`HttpOnly`/`SameSite` — set them in the app.
4. **Re-test** after changing proxy/app config; exit code 0 means no FAIL remains.
5. **Archive the dump and output** with the pentest evidence if this is client work.

## Expected output

```
WARN strict-transport-security: max-age=3600 is below 180 days (15552000)
FAIL content-security-policy: contains 'unsafe-inline'
WARN content-security-policy: contains wildcard source '*'
WARN x-content-type-options: missing; add nosniff
WARN x-frame-options: unexpected value 'allowall'
WARN referrer-policy: missing; add strict-origin-when-cross-origin
FAIL access-control-allow-origin: '*' with credentials true is invalid and dangerous
WARN server: version disclosed: 'nginx/1.18.0'
WARN set-cookie: cookie 'sid' missing secure, httponly, samesite=
INFO permissions-policy: not set (optional)
10 checks, 2 fail, 7 warn
```

Exit status: 0 when no FAIL, 1 when any FAIL, 2 when the file/URL cannot be read.

## Worked example

`examples/headers.txt` is a deliberately weak dump (short HSTS, CSP with
`'unsafe-inline'` and `*`, wrong X-Frame-Options, bare cookie, credentialed CORS
wildcard, versioned Server):

```bash
$ python3 scripts/header_check.py --headers examples/headers.txt
WARN strict-transport-security: max-age=3600 is below 180 days (15552000)
FAIL content-security-policy: contains 'unsafe-inline'
WARN content-security-policy: contains wildcard source '*'
WARN x-content-type-options: missing; add nosniff
WARN x-frame-options: unexpected value 'allowall'
WARN referrer-policy: missing; add strict-origin-when-cross-origin
FAIL access-control-allow-origin: '*' with credentials true is invalid and dangerous
WARN server: version disclosed: 'nginx/1.18.0'
WARN set-cookie: cookie 'sid' missing secure, httponly, samesite=
INFO permissions-policy: not set (optional)
10 checks, 2 fail, 7 warn
```

The two FAILs (CSP unsafe-inline, credentialed CORS wildcard) are blockers; the HSTS
and cookie warnings are quick proxy/app config fixes.

## Failure cases

- **HEAD fetch differs from GET**: CDNs sometimes add headers only on GET or return 405
  for HEAD. Use `curl -sI` / `curl -s -D -` and pass `--headers`.
- **Multiple Set-Cookie lines**: each one is checked separately; if your dump was
  flattened into one line with commas, cookie parsing may misread flags — capture raw
  headers.
- **CSP syntax not fully parsed**: only `unsafe-inline`, `unsafe-eval` and `*` are
  flagged; a weak policy using `http:` or broad host allowlists passes this check.
  Read the policy yourself for scope.
- **Frame protection**: `X-Frame-Options` is considered covered when CSP contains
  `frame-ancestors`; if you need legacy browser support, keep both.
- **HSTS on localhost/HTTP**: HSTS is meaningless over plain HTTP and can lock you out
  of dev domains; don't add it to non-TLS hosts.
- **Version banners**: some servers hide versions only when configured; an empty
  `Server:` header passes.

## Verify

```bash
python3 scripts/header_check.py --self-test
```

Asserts the weak sample raises FAILs for CSP and credentialed wildcard CORS, WARNs for
HSTS lifetime, X-Frame-Options, Server banner, cookie flags, nosniff and referrer
policy, and that a hardened header set produces no FAIL/WARN.
