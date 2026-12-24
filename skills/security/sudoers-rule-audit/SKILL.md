---
name: sudoers-rule-audit
description: Use when a sudoers file must be audited for privilege escalation that a line-by-line read misses — rule order, NOPASSWD+SETENV, shell-escapable commands, wildcards.
---

# Sudoers Rule Audit

`sudo -l` shows what *one* user ends up with; it does not show why. A sudoers file is
evaluated **last matching rule wins** per user+host, so a restrictive rule silently dies
when a broader one is appended below it, and `NOPASSWD: SETENV: /usr/bin/python3` is a
passwordless root shell that looks like a narrow deploy rule. This parses the file as
text (no sudo, no plugin) and names those traps with the line that causes them.

## When to use

- Before handing a server over, or after someone "just added one quick rule" on a ticket.
- An audit asks: which users can get a root shell without a password, and through which line?
- A restricted rule you wrote is not being honoured — find the later line that overrides it.
- Reviewing a `sudoers.d/` drop-in whose interaction with the main file is unclear.

Not for: editing sudoers (use `visudo -c -f` for syntax; this does not validate syntax),
`/etc/sudoers.d/` inclusion ordering (pass each file separately and read them in order),
or Windows/macOS ACLs. It reads one file; it does not resolve `@include`.

## Inputs

- One sudoers-format file: `scripts/sudoers_audit.py /etc/sudoers` or a drop-in copy.
  Reading `/etc/sudoers` directly needs root; `sudo cat /etc/sudoers > /tmp/s` first.
- Optional `--json` for machine output (one object per rule, with `problems`).

## Steps

1. Run the audit:

   ```bash
   python3 scripts/sudoers_audit.py examples/sudoers
   ```

2. Read the report top to bottom; every flagged line is one of these traps:
   - **overridden by line N (last matching rule wins)** — a later rule for the same
     user+host replaces this one entirely. sudoers does not union rules; order is
     security. Move the broad rule *above* the narrow one or narrow it.
   - **NOPASSWD** — no password. Not wrong by itself; read it together with the next two.
   - **shell-escapable command** — `vim`, `less`, `find`, `tar`, `awk`, `python3`,
     `git`, `docker`... can spawn a shell or run arbitrary code regardless of the
     argument list in the rule. With `NOPASSWD` that is a passwordless root shell.
   - **+ SETENV** — the user controls every environment variable of that command
     (`PYTHONPATH`, `LD_PRELOAD`, `PERL5OPT`...), so an interpreter or env-respecting
     binary becomes a root shell even when the path is a fixed script.
   - **wildcard path** — `*` in a sudoers path also matches spaces, so
     `/usr/bin/*` matches `/usr/bin/ssh attacker@host` and any argument after it.
   - **ALL commands: root-equivalent** / **(ALL) runas: any user** — treat as root.
3. Fix in this order: delete or narrow `ALL`, move/merge overriding rules, replace
   `NOPASSWD: <escapable>` with a wrapper script owned by root that does one thing,
   turn `SETENV:` into an explicit `env_keep` list.
4. Re-run until `0 rule(s) flagged` (exit 0), or until every remaining flag is
   documented and accepted.

## Expected output

The real run of `examples/sudoers` is shown once, in the worked example below. Shape:
one line per rule (`L<line> <users> -> <commands>`), one indented line per finding,
then `<n> rule(s) flagged`. Exit code 0 when nothing is flagged, 1 when any rule is,
2 when the file cannot be read.

## Worked example

`examples/sudoers` is a small server file: an `OPS` alias allowed to restart an app,
a "quick edit" ticket for `bob`, a deploy user, a contractor limited to `/usr/bin/*`,
and `dan` with two rules:

```bash
$ python3 scripts/sudoers_audit.py examples/sudoers
examples/sudoers: 6 rule(s)
  L8 alice,bob -> /usr/bin/systemctl restart app, /usr/bin/journalctl -u app
      overridden by line 11 (last matching rule wins)
  L11 bob -> /usr/bin/vim /etc/hosts
      shell-escapable command: /usr/bin/vim
      NOPASSWD
  L14 deploy -> /opt/deploy/bin/run.sh
      NOPASSWD
  L17 dan -> /usr/bin/systemctl restart app
      overridden by line 18 (last matching rule wins)
  L18 dan -> ALL
      ALL commands: root-equivalent
  L21 eve -> /usr/bin/*
      wildcard path /usr/bin/*: * matches spaces, so arguments can be smuggled
6 rule(s) flagged
```

What each finding means here:

- **L8 is flagged for `bob` only** — `alice` keeps the app-restart rule, but for `bob`
  the later L11 is the last match, so `bob` *loses* the restart permission and gains a
  passwordless `vim`. Two surprises in one line; move L11 above L8 or give bob a
  separate user alias.
- **L11** `NOPASSWD: /usr/bin/vim /etc/hosts` — `vim` with one file argument still
  allows `:!/bin/sh` from inside. Replace with `sudoedit` + `NOEXEC:` or a wrapper.
- **L14** `NOPASSWD: SETENV: /opt/deploy/bin/run.sh` — the script path is fixed, but
  `SETENV` lets `deploy` run it with `LD_PRELOAD=/tmp/evil.so`. Drop `SETENV:` and add
  the needed variables to `env_keep`.
- **L17 / L18** — the restricted restart rule is dead; `dan` has `ALL`. Delete L18 or
  delete L17, never both in this order.
- **L21** — `eve ALL=(root) /usr/bin/*` is every binary in `/usr/bin` with any
  arguments, including `/usr/bin/sudo`, `/usr/bin/env bash`, and anything copied there.

## Failure cases

- **`@include` / `#include` lines are not followed.** Run the audit on each included
  file; the combined result depends on include order, which only `visudo -c` sees.
- **Aliases are expanded, `!` negations are not evaluated.** `user ALL=(root) !/bin/sh`
  is reported as the command `/bin/sh` without the negation; read `!` by hand.
- **Line continuations (`\` at end of line) are not joined.** A rule wrapped across two
  lines is read as two broken lines; join them in the copy before auditing.
- **A `Cmnd_Alias` entry is one `path [args]` unit.** `Cmnd_Alias X = /usr/bin/less
  /var/log/*` is a single command; the audit treats it that way and flags `less`.
- **Basenames only.** `/opt/tools/less` is flagged because the basename is `less`;
  check the actual binary if the name is a coincidence.
- **Not a syntax checker.** A file with a missing comma still parses here and may
  mis-attribute commands. Always run `visudo -c -f <file>` first.

## Verify

```bash
python3 scripts/sudoers_audit.py --self-test
```

Builds a sudoers in memory and asserts, from sudoers(5) semantics (last match wins,
tag meanings, wildcard matching): `ALL` flagged root-equivalent, `NOPASSWD` flagged,
`vim` flagged escapable, `SETENV:`+`python3` flagged with the SETENV note, the first
`dan` rule flagged as overridden by the second, `/usr/bin/*` flagged as a wildcard,
alias expansion into commands, an unterminated quote not crashing, and a missing file
returning exit 2 with one `error:` line.
