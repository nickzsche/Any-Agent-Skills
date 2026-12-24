---
name: webhook-signature-verify
description: Use when checking an incoming HMAC webhook signature in constant time.
---

# Webhook Signature Verify

Verifies an HMAC-signed webhook payload the way a receiver should: hash the raw
bytes with the shared secret, compare against the signature header with a
constant-time comparison, and normalize provider prefixes like `sha256=`. It
answers valid/invalid only; it does not parse the payload or decide what to do
with the event.

## When to use

- Debugging why a webhook endpoint rejects deliveries ("is the signature wrong
  or is my handler reading the body wrong?").
- Testing a sender before pointing it at production (sign a sample payload and
  check it verifies).
- Writing the verification step into a new endpoint: run this first on a
  captured payload to confirm the exact bytes and algorithm.

Not for: JWT signatures, asymmetric (RSA/Ed25519) webhook schemes, replay
protection with timestamps, or verifying Stripe's multi-part `t=...,v1=...`
header format (this expects one plain or `algo=`-prefixed hex digest).

## Inputs

- The shared secret (keep it in an env var; never paste it into shell history
  you are saving).
- The raw request body: a file path, a literal string via `--payload`, or `-`
  to read stdin. Must be byte-identical to what the sender signed.
- The signature header value, with or without a `sha256=` prefix.
- `--algo` if the provider uses `sha512` (default `sha256`).

## Steps

1. Save the raw body to a file (do not re-serialize JSON — key order and
   whitespace change the digest).
2. Take the signature header value from the request headers.
3. Run `python3 scripts/verify_webhook.py --secret "$SECRET" --payload body.json --signature '<header>'`.
4. `VALID` (exit 0) means the bytes and the secret match. `INVALID` (exit 1)
   means: wrong secret, altered body, or wrong algorithm.
5. To test the sender side, compute the expected digest yourself in the same
   language as the sender and compare; do not change the secret to make it pass.
6. To check a Stripe-style header, first extract the `v1=` part and its signed
   payload (`<timestamp>.<body>`) and pass those in; see failure cases.

## Expected output

Single line: `VALID` with exit code 0, or `INVALID` with exit code 1. Usage
errors exit 2. Using `sha1` or `md5` prints a warning to stderr because both
are weak for MACs.

## Worked example

Compute the expected signature independently first (OpenSSL, not this script), so the
check is not grading itself:

```bash
$ printf '%s' '{"event":"ping"}' | openssl dgst -sha256 -hmac test-secret
SHA2-256(stdin)= 1948becfc8e40fd416f0431da9555961532a0de3b28a4e74200e91a0ead6c60d
```

Then verify the delivery with the header value as the sender would send it:

```bash
$ python3 scripts/verify_webhook.py --secret test-secret --payload '{"event":"ping"}' --signature sha256=1948becfc8e40fd416f0431da9555961532a0de3b28a4e74200e91a0ead6c60d
VALID
$ python3 scripts/verify_webhook.py --secret test-secret --payload '{"event":"pong"}' --signature sha256=1948becfc8e40fd416f0431da9555961532a0de3b28a4e74200e91a0ead6c60d
INVALID
$ echo $?
1
```

Compare across cases: flipping the last hex digit, changing one byte of the
payload, or using a different secret each prints `INVALID` and exits 1; an
uppercase digest or a `sha256=` prefix still verifies because both are
normalized before comparison.

## Failure cases

- **Re-serialized JSON**: `json.dumps(json.loads(body))` reorders keys or
  changes spacing and breaks the digest. Always verify the raw bytes.
- **Trailing newline**: `echo` adds `\n` that the sender did not sign. Use
  `printf` or read the file directly.
- **Signature header trimming**: the script strips whitespace and lowercases the
  hex; anything else in the header (e.g. `t=1700000000,v1=abc`) is treated as
  the digest and fails.
- **Wrong algorithm**: sha256 default vs a sender using sha512 yields invalid
  even with the right secret; pass `--algo sha512`.
- **Empty secret**: not rejected explicitly; an empty secret will verify only
  if the sender also signed with an empty key, which is a misconfiguration —
  validate the secret is non-empty in your handler.
- **Timing side channel**: `hmac.compare_digest` is used, so length and content
  comparison do not leak timing; do not replace it with `==`.

## Verify

```bash
python3 scripts/verify_webhook.py --self-test
```

Checks that a correct digest verifies, `sha256=` + uppercase still verifies, and
four tampered inputs (flipped digit, wrong secret, added byte, junk string) all
fail. Prints `self-test ok`.
