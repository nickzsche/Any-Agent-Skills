---
name: jwt-inspect-unverified
description: Use when you hold a JWT and need to see its header, claims and expiry without a debugger or online decoder — no signature check.
---

# JWT Inspect (Unverified)

Decodes the header and payload of a JSON Web Token and prints the claims with
human-readable `iat` / `nbf` / `exp` timestamps and an expired / valid status.
It **never verifies the signature** — the output is for inspecting a token you
already have, never for making an authorisation decision.

## When to use

- "Why does this token keep expiring?" — read `exp` and `iat`.
- Checking which `alg` a provider issues before configuring verification.
- Seeing the claim names (`sub`, `scope`, `tenant`) a service expects.

Not for: validating tokens in code (use your library's `verify` with the key
or JWKS), or inspecting tokens you are not authorised to read.

## Inputs

The token as the first argument (or paste it; never commit real tokens).
`--json` for machine output.

## Steps

1. Copy the token from the request header, cookie or log.
2. Run `python3 scripts/jwt_decode.py <token>`.
3. Read `exp` and `Status`; a token that is "valid" here may still have a bad
   signature.
4. Redact the token and any personal claims before sharing the output.

## Expected output

Header, claims, timestamp claims in ISO and Unix form, expiry status and a
reminder that the signature was not verified.

## Worked example

```bash
$ python3 scripts/jwt_decode.py eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJ1MSIsImV4cCI6MTc5ODExODgzNn0.c2ln
Header : {"alg": "HS256", "typ": "JWT"}
Claims : {"sub": "u1", "exp": 1798118836}
expires : 2026-12-24T13:27:16Z  (1798118836)
Status : valid for 3599 s
(signature NOT verified)
```

## Failure cases

- **Not three parts** (a session cookie, an opaque API key) exits 2.
- **Payload is not JSON** exits 2; some providers use encrypted JWTs (5 parts)
   which this tool does not handle.
- **`alg: none`** prints fine — that is a finding, not an error; a token with
   `alg: none` accepted by a server is a vulnerability.
- **Clock skew**: `expired` is computed against the local clock; a few
   seconds of difference is normal.
- **Tokens are secrets**: do not paste live tokens into web decoders; this
   tool runs locally for that reason.

## Verify

```bash
python3 scripts/jwt_decode.py --self-test
```

The self-test builds a token with a known `exp`, checks decoding and the
not-expired status, then an expired token, then rejection of a two-part
input. It makes no network calls.
