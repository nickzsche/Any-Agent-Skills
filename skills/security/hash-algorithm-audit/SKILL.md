---
name: hash-algorithm-audit
description: Use when scanning source code for weak hash and cipher usage (MD5, SHA-1, DES, RC4).
---

# Hash Algorithm Audit

Greps source files for APIs that instantiate MD5, SHA-1, DES, or RC4 across
Python, JavaScript/TypeScript, Java, Go and common ports. It reports file, line,
algorithm label and the matching snippet so you can judge context — it does not
decide whether the use is security-relevant or purely a checksum.

## When to use

- Pre-audit sweep before a pentest or compliance checklist on a codebase.
- Finding `hashlib.md5` used for passwords, tokens, or signatures.
- Checking a dependency or vendored code you are about to trust.
- Reviewing a PR that touches auth, signing, or session code.

Not for: checking password *storage* parameters (bcrypt/argon2 cost), TLS
config, or runtime verification that a produced digest is wrong. SHA-1 used for
non-security checksums (git-style object ids, cache keys) is still reported —
judge it yourself.

## Inputs

- A file or directory path. Directories are walked recursively.
- Optional `--ext .py,.js` to change which extensions are scanned (defaults to
  `.py .js .ts .jsx .tsx .java .go .rb .php .cs .kt .c .cpp .rs`).
- Directories `.git`, `node_modules`, `__pycache__`, `.venv`, `venv`, `dist`,
  `build`, `vendor` are skipped automatically.

## Steps

1. Run `python3 scripts/weak_hash_scan.py path/to/repo`.
2. Read each `path:line: [LABEL] snippet` line. Confirm the call is not inside
   a comment, test fixture, or benign cache key.
3. Classify each hit: security-relevant (password, token, signature, integrity
   check) must be replaced with SHA-256+ or a password hash; checksum-only
   usage is a note, not a bug.
4. Re-run after fixes until it prints `0 weak-hash hits` and exits 0.
5. For Java/Go/Node specifics the patterns cover `MessageDigest.getInstance`,
   `crypto.createHash`, `crypto/md5.New`, `DES.new`, `RC4`; if a framework
   wraps these, search for the wrapper separately.

## Expected output

Zero or more lines `file:line: [MD5|SHA-1|DES|RC4] <snippet up to 100 chars>`
followed by a blank line and `N weak-hash hits`. Exit code 1 if N > 0, 0 if
clean.

## Worked example

Scan a Python project that still hashes cache keys with MD5:

```bash
$ python3 scripts/weak_hash_scan.py examples/app
examples/app/auth.py:5: [SHA-1] digest = hashlib.sha1((token + salt).encode()).hexdigest()
examples/app/cache.py:7: [MD5] key = hashlib.md5(url.encode()).hexdigest()

2 weak-hash hits
```

`auth.py` hashes a token with SHA-1 and must move to HMAC-SHA256 or a proper
token scheme; `cache.py` is a checksum use (acceptable, note it).

## Failure cases

- **Indirect construction**: `getattr(hashlib, "md5")`, `algo = "sha" + "1"`,
  or a config-driven algorithm name are not matched.
- **Wrapper libraries**: `passlib.hash.md5_crypt`, `Crypto.Hash.MD5.new` (the
  `Crypto.Hash` import line matches the `MD5.new` pattern only when called),
  and ORM helpers are missed unless they call the listed APIs.
- **`.git`/`vendor` skipped** — if you intentionally want to scan vendored
  code, copy it out or pass the file path directly.
- **Non-code files** (`.sql`, `.yaml`) are not scanned unless added to `--ext`.
- **False positives**: `md5(` in prose, a function named `md5_file` matches the
  `md5(` pattern only when followed by `(`, so a comment like "md5() is weak"
  will be reported; cross-check the snippet.
- **Binary/encoding** files read with `errors="ignore"`; a hit in a generated
  bundle may just be a bundled library.

## Verify

```bash
python3 scripts/weak_hash_scan.py --self-test
```

Creates a temp directory with an MD5-using file, a clean SHA-256 file, and a JS
file calling `createHash('sha1')`; asserts exactly the MD5 and SHA-1 files are
reported. Prints `self-test ok`.
