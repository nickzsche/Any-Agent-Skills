---
name: ssh-config-audit
description: Use when an ~/.ssh/config has grown by hand and you need to catch duplicate Host blocks, Host * ordering traps, bad ports and missing keys. Parses the file read-only and reports each finding with its line number.
---

# SSH Config Audit

An `~/.ssh/config` that has been edited for years collects duplicate `Host` blocks,
a `Host *` placed at the top that silently overrides everything below it, and
`IdentityFile` paths that no longer exist. `ssh -G host` shows the effective config
for one host; this audits the whole file at once and points at line numbers.

## When to use

- `ssh host` connects with unexpected user/port/key and you cannot see why.
- Reviewing an `~/.ssh/config` before copying it to a new machine.
- After adding a `Host *` defaults block or a `ProxyJump`.
- Periodic hygiene check of a dotfiles repo.

Not for: auditing `sshd_config` on servers (server-side options differ), verifying
key permissions (use `ls -l ~/.ssh`), or checking network reachability.

## Inputs

- Path to an OpenSSH client config, typically `~/.ssh/config`.
- Optional `--json` for machine-readable output, `--allow-wildcard-first` to silence
  the ordering warning when `Host *` first is deliberate.

## Steps

1. **Back up the file first** (the script is read-only, but you are about to edit):

   ```bash
   cp ~/.ssh/config ~/.ssh/config.bak
   ```

2. **Run the audit**:

   ```bash
   python3 scripts/ssh_audit.py ~/.ssh/config
   ```

3. **Fix findings top to bottom**:
   - `ERROR duplicate Host 'x'`: OpenSSH merges both blocks; the first value of each
     option wins. Merge them into one block and delete the second.
   - `WARN Host 'x' comes after Host '*'`: OpenSSH takes the first value seen for each
     keyword, so options set in `Host *` cannot be overridden by later blocks. Move
     `Host *` to the bottom of the file, or scope it (`Host *.example.com`).
   - `ERROR invalid Port`: port must be 1–65535. Fix the typo.
   - `WARN ProxyJump 'x' is not a Host alias defined earlier`: define `Host x` before it
     is referenced, or use `user@host:port` directly.
   - `WARN IdentityFile ... not found`: the key path does not exist (e.g. copied config
     from another machine). Fix the path or remove the line.
4. **Re-run** until only the findings you have consciously accepted remain.
5. **Test one affected host** with `ssh -G <host> | grep -E '^(user|hostname|port|identityfile) '`
   to confirm the effective values.

## Expected output

```
WARN  line 1: IdentityFile '~/.ssh/web_prod' not found on disk
ERROR line 7: duplicate Host 'web-prod' (first at line 1)
WARN  line 13: Host 'db' comes after Host '*' (line 10); options from '*' win and cannot be overridden
ERROR line 13: invalid Port '70000' for db
WARN  line 13: ProxyJump 'bastion' is not a Host alias defined earlier
WARN  line 18: Host 'app-*' comes after Host '*' (line 10); options from '*' win and cannot be overridden
6 findings
```

Exit status: 0 when no ERROR findings, 1 when any ERROR exists, 2 if the file cannot
be read.

## Worked example

`examples/config` reproduces the classic hand-edited mess: a missing key, a duplicate
`web-prod` block, a `Host *` in the middle, an out-of-range port, and a `ProxyJump` to
an undefined alias:

```bash
$ python3 scripts/ssh_audit.py examples/config
WARN  line 1: IdentityFile '~/.ssh/web_prod' not found on disk
ERROR line 7: duplicate Host 'web-prod' (first at line 1)
WARN  line 13: Host 'db' comes after Host '*' (line 10); options from '*' win and cannot be overridden
ERROR line 13: invalid Port '70000' for db
WARN  line 13: ProxyJump 'bastion' is not a Host alias defined earlier
WARN  line 18: Host 'app-*' comes after Host '*' (line 10); options from '*' win and cannot be overridden
6 findings
```

The fix: merge the two `web-prod` blocks, move `Host *` to the end, change port
`70000` to `22` (or the real port), define `Host bastion`, and correct/remove the
`IdentityFile`.

## Failure cases

- **`Host *` at the top is sometimes intentional** (universal defaults like
  `AddKeysToAgent yes`). It only breaks things when a later block tries to set the same
  keyword. `--allow-wildcard-first` silences the ordering warning; still check that no
  later block needs to override a keyword set in `*`.
- **Duplicate Host patterns across blocks are not always errors**: `Host a` twice
  merges options intentionally in some setups. The tool reports them so you decide;
  fix if the duplication is accidental.
- **Include files** (`Include ~/.ssh/config.d/*`) are not followed. Audit the included
  files separately; references across included files cannot be resolved here.
- **Match blocks** (`Match host ...`) are parsed as options under the previous Host
  block; findings inside `Match` blocks may be misattributed to the last `Host`. Review
  by line number.
- **Token/key lines with `~` user** are checked against the current `$HOME`, not another
  user's home; a key valid for root will show missing when run as your user.
- **Wildcard overlaps** like `Host web-*` and `Host web-1` are not checked; only
  duplicate exact patterns and `Host *` ordering are flagged.

## Verify

```bash
python3 scripts/ssh_audit.py --self-test
```

Asserts the sample config yields the duplicate, bad-port, undefined-ProxyJump and
missing-IdentityFile findings, that `Host *` before a concrete host warns and
`--allow-wildcard-first` suppresses it, and that a clean config yields no findings.
