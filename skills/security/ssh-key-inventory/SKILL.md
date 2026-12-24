---
name: ssh-key-inventory
description: Use when auditing SSH authorized_keys or *.pub files for weak key types, small RSA moduli, duplicates and leaked private keys without running ssh-keygen.
---

# SSH Key Inventory

`ssh-keygen -lf` only works one file at a time and does not tell you that the same key
is authorised on three hosts or that a 1024-bit RSA key is still in
`authorized_keys`. This parses authorized_keys and `*.pub` lines directly, computes the
OpenSSH SHA256 fingerprint from the key blob, reports type and bit size, and flags
weak keys, duplicates across files and private key material left in a public file.

## When to use

- Auditing `~/.ssh/authorized_keys` on a server or a backup copy of it.
- Checking whether an old 1024-bit RSA key is still authorised.
- Finding the same public key added from multiple machines or jobs.
- Verifying that a key rotation removed all copies of the old key.
- Checking a directory of `*.pub` files before importing them somewhere.

Not for: verifying a key actually grants login, checking `~/.ssh/config` (see
`ssh-config-audit`), or inspecting certificates beyond flagging them.

## Inputs

- One or more paths: files (authorized_keys, `*.pub`, exported lists) or directories
  (directories are scanned for `authorized_keys*` and `*.pub` only).
- Optional `--json` for machine-readable output.

Lines may include authorized_keys options before the key type (e.g.
`command="/bin/true"`); the options are kept in the JSON output and ignored for
parsing. Comment-only and blank lines are skipped.

## Steps

1. **Run the inventory** over the files or directory:

   ```bash
   python3 scripts/ssh_key_inventory.py ~/.ssh/authorized_keys ~/.ssh/*.pub
   ```

2. **Read each key line**: type, bits, `SHA256:...` fingerprint, `file:line`, status
   and comment:
   - `ok` — supported type and acceptable size.
   - `weak: RSA 1024 bits < 2048` — replace with ed25519 or RSA ≥ 3072.
   - `weak: DSA key` — ssh-dss is deprecated; remove.
   - `duplicate` — the same fingerprint appears more than once; collapse it.
   - `certificate, not a raw key` — a `-cert-v01@openssh.com` entry; review separately.
3. **Check for private key material**: any scanned file containing `PRIVATE KEY` is
   listed at the end — a public file must never hold one. Move it to a `0600` file.
4. **Compare fingerprints with `ssh-keygen -lf <file>`** for spot-checking: the
   `SHA256:...` values must match exactly.
5. **Remediate and re-run** until exit code 0: delete duplicates and weak keys, delete
   the private block from the shared location.

## Expected output

```
4 key(s) in 1 file(s)
  ssh-ed25519 256b SHA256:ZkAslGjFiUHdGf/WUL8rQvkib4PTvQatUV0OUQSncCA authorized_keys:1 -> duplicate  [alice@example.com]
  ssh-rsa 512b SHA256:fJ1STGfJdOzhNkIX7Q++SCrDgtUhR1aOgk3/gP4kdYs authorized_keys:2 -> weak: RSA 512 bits < 2048  [legacy@old-box]
  ssh-ed25519 256b SHA256:ZkAslGjFiUHdGf/WUL8rQvkib4PTvQatUV0OUQSncCA authorized_keys:3 -> duplicate  [alice@example.com]
  ssh-rsa 2048b SHA256:xpw2cnsEb0DfAZM8KzytyMw5obOU4h2SkM4B/1eCAac authorized_keys:4 -> ok  [deploy@ops]
DUPLICATE SHA256:ZkAslGjFiUHdGf/WUL8rQvkib4PTvQatUV0OUQSncCA appears 2x
3 key(s) flagged, 1 duplicate fingerprint(s), 0 file(s) with private keys
```

(exit 1)

Exit status: 0 when every key is ok and no private blocks exist, 1 when any key is
flagged or a private key is found, 2 on missing paths or unreadable files.

## Worked example

`examples/authorized_keys` contains a duplicated ed25519 key, a 512-bit RSA key and a
2048-bit RSA key:

```bash
$ python3 scripts/ssh_key_inventory.py examples/authorized_keys
4 key(s) in 1 file(s)
  ssh-ed25519 256b SHA256:ZkAslGjFiUHdGf/WUL8rQvkib4PTvQatUV0OUQSncCA authorized_keys:1 -> duplicate  [alice@example.com]
  ssh-rsa 512b SHA256:fJ1STGfJdOzhNkIX7Q++SCrDgtUhR1aOgk3/gP4kdYs authorized_keys:2 -> weak: RSA 512 bits < 2048  [legacy@old-box]
  ssh-ed25519 256b SHA256:ZkAslGjFiUHdGf/WUL8rQvkib4PTvQatUV0OUQSncCA authorized_keys:3 -> duplicate  [alice@example.com]
  ssh-rsa 2048b SHA256:xpw2cnsEb0DfAZM8KzytyMw5obOU4h2SkM4B/1eCAac authorized_keys:4 -> ok  [deploy@ops]
DUPLICATE SHA256:ZkAslGjFiUHdGf/WUL8rQvkib4PTVQatUV0OUQSncCA appears 2x
3 key(s) flagged, 1 duplicate fingerprint(s), 0 file(s) with private keys
```

The duplicated ed25519 key (lines 1 and 3) should be reduced to one entry, and the
512-bit RSA key on line 2 removed before it can be used for access.

## Failure cases

- **Key types not in the list** (e.g. `ssh-ed448`, `sk-ecdsa-sha2-nistp384@openssh.com`)
  are skipped silently — count the keys against `wc -l` of non-comment lines.
- **Options with spaces inside quotes** (`command="/usr/bin/a b"`) currently split on
  whitespace before finding the key type; the key is still found because the type
  token is searched anywhere in the line, but the options string is truncated.
- **Fingerprint format**: standard SHA256 base64 without padding, matching
  `ssh-keygen -lf`; MD5 fingerprints are not produced.
- **Bit size for ECDSA** comes from the curve name (`nistp256` → 256); unusual curves
  report `?b`.
- **known_hosts files** contain hostnames before the key type; the parser tolerates
  that, but multiple comma-separated hosts on one line still resolve to one key.
- **Certificates** are flagged but their CA/validity fields are not inspected.
- **Private key text detection** is a plain `PRIVATE KEY-----` substring check; an
  encrypted private key is still flagged and must be moved.

## Verify

```bash
python3 scripts/ssh_key_inventory.py --self-test
```

Builds real key blobs in memory (ed25519 32-byte key, 512-bit and 2048-bit RSA) and
asserts type parsing, bit sizes, SHA256 fingerprint format, options extraction, weak
and duplicate detection, private-key file detection, temp-directory scanning, JSON
serialisation and missing-path error.
