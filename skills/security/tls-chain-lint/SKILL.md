---
name: tls-chain-lint
description: Use when a TLS certificate works in a browser but curl, Java or a webhook sender rejects it, a server refuses to start with "key values mismatch", or a renewed fullchain.pem must be checked before deployment.
---

# TLS Chain Lint

Checks every certificate in a PEM bundle: order, issuer links, dates, host names and purpose.
The usual quick checks give false comfort:

- **`openssl x509 -in fullchain.pem -text` reads only the first certificate.** A missing, expired
  or wrong intermediate further down is not shown.
- **Matching issuer and subject names prove nothing.** When a CA renews its intermediate, the old
  and the new one often have the same name and different keys. The link is the key identifier.
- **A browser test hides a missing intermediate.** Browsers cache or download it. curl on Linux,
  Java and Python do not.
- **`openssl verify -verify_hostname` accepts the CN** when there is no subjectAltName. Browsers
  and Python do not.

## When to use

- "Works in Chrome", but an API client reports `unable to get local issuer certificate`.
- Before deploying a renewed certificate, or a bundle somebody assembled by hand.
- nginx, HAProxy or Python fails to load a certificate and key pair.

Not for: protocol versions and cipher suites, revocation (OCSP, CRL), certificate signing
requests, or judging whether a public CA is trusted.

## Inputs

- A PEM file with one or more certificates (`fullchain.pem`). DER and PKCS#12 files must be
  converted first, see Failure cases.
- `--host NAME`, repeatable: every name clients connect to, including the bare domain.
- `--pubkey FILE`: the public half of the server key, to check that key and certificate match.
- `--at YYYY-MM-DD` checks as of another date, `--warn-days N` changes the 21-day expiry warning.
- `--json` for machine output.

## Steps

1. Get the bundle. For a running server, take what it really sends, not the file you think it uses:

   ```bash
   openssl s_client -connect HOST:443 -servername HOST -showcerts </dev/null > served.pem
   ```

   Without `-servername` you may get the certificate of another virtual host.

2. Export the public key on the server. The private key stays there:

   ```bash
   openssl pkey -in privkey.pem -pubout -out server.pub
   ```

3. Run the check from this folder:

   ```bash
   python3 scripts/tls_chain_lint.py --host HOST --pubkey server.pub served.pem
   ```

   Fix `high` findings first:

   | Rule | Fix |
   |---|---|
   | `missing-intermediate` | Append the issuer. Its URL is in the certificate: `openssl x509 -in cert.pem -noout -ext authorityInfoAccess` (the download is often DER) |
   | `issuer-key-mismatch` | Replace the intermediate with the current one from the same URL; do not reuse last year's file |
   | `leaf-not-first`, `wrong-order` | Order: server certificate, its issuer, the issuer of that one |
   | `joined-pem` | Add the missing newline between the two blocks |
   | `key-mismatch` | Certificate and key are from different renewals; deploy the matching pair |
   | `host-not-covered`, `no-san` | Reissue with every name in subjectAltName. `*.a.com` covers neither `a.com` nor `x.y.a.com` |
   | `private-key-in-bundle` | Move the key to its own file. If the bundle was shared, replace the key |

4. The script compares names, key identifiers and dates but **does not verify signatures**. Let
   OpenSSL do that, with only the first certificate as the target:

   ```bash
   openssl x509 -in served.pem -out leaf.pem
   openssl verify -untrusted served.pem leaf.pem
   ```

   For a private CA add `-CAfile root.pem`.

5. Deploy, reload the server, and repeat steps 1 and 3 on the served chain. A server that was not
   reloaded still sends the old certificate.

## Expected output

One line per certificate (`#n role subject <- issuer, expires date`), the CA the client must
already trust, then `[severity] rule: message` and a count. Exit code 1 if there is a high
finding, 0 if not, 2 if a file cannot be read or holds no certificate.

## Worked example

`examples/renewed-ca.pem` was put together by adding last year's intermediate to a new
certificate. All names line up:

```bash
$ python3 scripts/tls_chain_lint.py --at 2026-12-25 --host shop.example examples/renewed-ca.pem
#1 server www.shop.example <- Example Issuing CA, expires 2027-02-01
#2 CA     Example Issuing CA <- Example Root, expires 2026-06-01
#3 root   Example Root <- Example Root, expires 2040-01-01
client must already trust: Example Issuing CA
[high] issuer-key-mismatch: #2 has the right name (Example Issuing CA) but another key: #1 was signed by key d1f7d9b520f3aa09, this is b2ce4ca042f7d6df. The CA renewed; get the current intermediate
[high] expired: #2 (Example Issuing CA) expired 2026-06-01
[high] host-not-covered: shop.example is not in: *.shop.example, api.example, 192.0.2.10
[medium] unused: #3 (Example Root) is not linked to the server certificate
3 high, 1 medium, 0 low
$ echo $?
1
```

- The certificate was signed by the new `Example Issuing CA`; #2 is the old one. Replacing the
  expiry date alone would not help, the key is different.
- #3 is reported as unused because the chain breaks at #2. A root does not belong in the bundle
  anyway.
- `*.shop.example` does not cover the bare `shop.example`. The certificate must be reissued.

OpenSSL 3.0.13 agrees, but its message names neither the wrong intermediate nor its expiry
(`leaf.pem`, `old.pem` and `root.pem` are the three certificates of the bundle):

```text
error 20 at 0 depth lookup: unable to get local issuer certificate
error leaf.pem: verification failed
```

With the current intermediate, and the key check:

```bash
$ python3 scripts/tls_chain_lint.py --at 2026-12-25 --host www.shop.example --pubkey examples/server.pub examples/good.pem
#1 server www.shop.example <- Example Issuing CA, expires 2027-02-01
#2 CA     Example Issuing CA <- Example Root, expires 2031-01-01
client must already trust: Example Root
0 high, 0 medium, 0 low
```

## Failure cases

- **`error: ...: no CERTIFICATE block found`.** The file is DER or PKCS#12. Convert it:
  `openssl x509 -inform DER -in c.cer -out c.pem`, or
  `openssl pkcs12 -in c.p12 -nokeys -out c.pem`.
- **The chain needs two intermediates and only one is there.** The script cannot know that the
  issuer named in "client must already trust" is not a root. Look that name up in the client's
  trust store; step 4 fails with error 2 or 20 if it is absent.
- **Old clients fail although everything is clean.** The root may be newer than their trust store
  (old Android, old Java). Ask the CA for a cross-signed chain.
- **`unused` on a cross-signed bundle.** Two certificates with the same name and key are
  alternatives, and the script follows the one that is valid longest. Keep both if the CA's
  instructions say so.
- **A certificate without key identifiers** is linked by name only, so a wrong key goes
  unnoticed. Step 4 catches it.
- **The served chain is clean but one client still fails.** A proxy, load balancer or second
  address may answer that client. Run step 1 against every address in DNS (`-connect IP:443`).

## Verify

```bash
$ python3 scripts/tls_chain_lint.py --self-test
self-test ok
```

The certificates in `examples/` come from a private test CA made with `openssl ca` and contain no
keys. The self-test expects the results OpenSSL 3.0.13 gave for the same files (`good.pem`,
`renewed-ca.pem`, `leaf-only.pem`, `swapped.pem`, `no-san.pem`), plus rules from RFC 5280 and
RFC 6125. After a deployment, the served chain must give `0 high` and step 4 must print `OK`.
