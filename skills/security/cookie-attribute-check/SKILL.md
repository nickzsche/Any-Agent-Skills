---
name: cookie-attribute-check
description: Use when Set-Cookie headers need auditing for Secure, HttpOnly and SameSite flags.
---

# Cookie Attribute Check

Parses `Set-Cookie` header values and reports missing or contradictory security
attributes: `Secure`, `HttpOnly`, `SameSite`, `Domain` scope, and the
`__Host-` / `__Secure-` prefix rules. It only reads the header string; it does
not send requests, follow redirects, or evaluate CSP.

## When to use

- Reviewing a login response's `Set-Cookie` before shipping.
- Auditing a captured `cookies.txt` from a proxy for a pentest report.
- Checking that a framework's session cookie meets browser requirements for
  `SameSite=None`.

Not for: cookie jar state in a browser, `Cookie:` request headers, or
third-party cookie blocking behaviour, which is browser policy, not header
content.

## Inputs

- `--header` one `Set-Cookie` value (without the header name).
- Or `--file` with one value per line; `#` lines are ignored.
- Optional `--json` for machine output.

## Steps

1. Copy the header value from the response (`curl -sI` or the proxy).
2. Run the script. Exit status is 1 when any cookie has a HIGH finding.
3. Fix in order: add `Secure` (needs HTTPS), `HttpOnly`, and a `SameSite`
   attribute (`Lax` by default, `Strict` for state-changing cookies).
4. Re-run until every line prints `ok` or only INFO.

## Expected output

One block per cookie listing its attributes and findings sorted by severity,
or `ok`.

## Worked example

```bash
$ python3 scripts/cookie_audit.py --header 'sid=abc; Path=/; HttpOnly'
sid  [httponly, path]
  HIGH   missing Secure
  MEDIUM missing SameSite
  INFO   no Max-Age/Expires: session cookie
```

A session cookie without `Secure` is sent over plain HTTP; without `SameSite`
it is sent on cross-site POSTs. Add `Secure; SameSite=Lax` and the block
clears.

## Failure cases

- **`SameSite=None` without `Secure`** is rejected by Chrome and Firefox; the
  cookie is dropped entirely. Flagged HIGH.
- **`__Host-` prefix violations** (any `Domain`, or `Path` not `/`) make the
  browser reject the cookie.
- **Leading-dot `Domain=.example.com`** widens the cookie to every subdomain,
  including ones you do not control.
- **Empty header** raises `ValueError`.
- **Framework defaults**: some frameworks set `Secure` only when the request
  is HTTPS — a header captured over HTTP may be missing it in production.

## Verify

```bash
python3 scripts/cookie_audit.py --self-test
```

Checks a bare cookie → two missing-flag findings, a fully hardened cookie → no
findings, `SameSite=None` + `Secure` → only INFO, `__Host-` rules, and an
empty-header error.
