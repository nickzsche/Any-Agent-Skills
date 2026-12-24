---
name: permission-bit-audit
description: Use when a server or repo tree may have world-writable files, setuid binaries or world-readable secrets.
---

# Permission Bit Audit

Walks a directory tree and reports risky Unix permission bits: world-writable
files and directories, setuid/setgid files, and secret-named files readable by
other users. It reads metadata only and never changes permissions.

## When to use

- After copying a project to a server and before exposing it to other users.
- Reviewing a home directory, web root or deployment bundle for `chmod 777`
  leftovers.
- A compliance or security review asks for evidence of world-writable paths.
- Checking that `.env`, `*.pem` and key files are not group/world readable.

Not for: Windows ACLs, SELinux/AppArmor labels, mount options, or ownership
correctness (the tool reports bits, not who owns them). It does not check
container image layers.

## Inputs

- A directory to scan (`root`, default `.`).
- Symlinks are skipped; `.git` and `node_modules` directories are not
  descended into.
- Optional `--json` for machine-readable findings.

## Steps

1. Run on the target root:
   `python3 scripts/perm_audit.py /srv/app`.
2. Fix findings by severity:
   - `CRITICAL` world-writable: `chmod o-w <path>`; for directories usually
     `chmod 755` (or 750 if only a service user needs access).
   - `WARN` setuid/setgid: confirm the binary needs it; otherwise
     `chmod u-s`/`g-s`.
   - `WARN` secret file world-readable: `chmod 600` for files, `chmod 700`
     for the directory holding them.
3. Re-run to confirm `0 finding(s)` and exit code 0.
4. Wire it into a periodic check or post-deploy step; exit code 1 means
   findings remain.

Sensitive-name matching covers `.env`, `.env.*`, `.netrc`, `.npmrc`, `.pypirc`,
`id_rsa*`, `id_ed25519*`, `*.pem`, `*.key`, `*.p12`, `*.pfx`, `*.kdbx`, and names
containing `credential` or `secret`.

## Expected output

One line per finding: severity, octal mode, issue, path. Then a count of
findings and paths scanned.

## Worked example

A temp tree with a world-writable file, a 777 directory, a 644 `.env`, a 4755
binary and a clean 600 file:

```bash
$ python3 scripts/perm_audit.py /tmp/demo
CRITICAL 0o777   world-writable             /tmp/demo/env
CRITICAL 0o666   world-writable             /tmp/demo/open.txt
WARN     0o644   secret file world-readable /tmp/demo/.env
WARN     0o4755  setuid                     /tmp/demo/suid-helper
4 finding(s) in 5 path(s) under /tmp/demo
```

Exit code is 1; `chmod 644 open.txt` and `chmod 755 env` leave two warnings,
and fixing `.env`/setuid leaves none.

## Failure cases

- **Ownership is not checked**: a file owned by the wrong user but mode 600 is
  not reported. Use `find -not -user` or your config management for that.
- **ACLs and capabilities** (`setcap`) are not inspected; a binary can have
  elevated capabilities without setuid bits.
- **World-readable ordinary files** are not reported — only secret-named ones —
  so most system files stay quiet.
- **Symlinks** are skipped entirely, including symlinks to secret files.
- **Permission errors** while walking a path are ignored (the path is not
  counted); run as a user that can read the tree for complete coverage.
- Non-directory root exits 2.

## Verify

```bash
python3 scripts/perm_audit.py --self-test
```

The self-test creates a temporary tree with each finding type (666 file, 777
directory, 4755 setuid file, 644 `.env`, clean 600 file) and asserts the exact
issue set, counts and severity split.
