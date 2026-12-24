---
name: systemd-unit-lint
description: Use when reviewing systemd .service unit files and you want to catch missing ExecStart, oneshot restart loops, root services and absent hardening flags.
---

# Systemd Unit Lint

A hand-written unit file usually fails in one of a few predictable ways: oneshot
units with `Restart=always` that restart forever, relative `ExecStart` with no
`WorkingDirectory`, services running as root, or no hardening at all. This parses unit
files and reports errors and warnings per file, exit 1 on errors.

## When to use

- Before copying a new `.service` file into `/etc/systemd/system/`.
- Reviewing an ops PR that edits units or timers.
- Auditing existing units for root services and missing sandboxing.
- Debugging why `systemctl start` keeps restarting a one-shot job.
- Writing a hardening checklist for a host.

Not for: `systemctl cat`, active state, journal logs, `.timer`/`.socket`/`.target`
files (only `[Service]` is linted), or verifying that the ExecStart binary exists.
No `systemd-analyze` invocation — this is static text linting.

## Inputs

- One or more `.service` files (paths).
- Optional `--strict` — treat warnings as errors too.

Checks:
- **error** `no-service-section`, `missing-execstart`, `relative-execstart`,
  `no-workdir`, `oneshot-restart`.
- **warn** `no-restart`, `runs-as-root`, `no-hardening` (NoNewPrivileges,
  ProtectSystem, PrivateTmp, ProtectHome), `shell-vars` (`$VAR` in ExecStart without
  `sh -c`).

## Steps

1. **Run the linter**:

   ```bash
   python3 scripts/systemd_unit_lint.py /etc/systemd/system/*.service
   ```

2. **Fix errors first**:
   - `Type=oneshot` + `Restart=always` → use `Restart=no` (oneshot exits after one run;
     scheduled work belongs in a `.timer`).
   - `ExecStart=python3 x.py` → absolute path `/usr/bin/python3 /srv/x/x.py`, or set
     `WorkingDirectory=`.
   - Missing `ExecStart` → add it (drop-ins may supply it, but the file should say so).
3. **Review warnings**:
   - `User=sync` + run as non-root where possible; use `DynamicUser=yes` for trivial
     workers.
   - Add hardening lines as appropriate: `NoNewPrivileges=true`,
     `ProtectSystem=strict`, `PrivateTmp=true`, `ProtectHome=true`.
   - Add `Restart=on-failure` (with `RestartSec=`) for long-running services.
4. **Check `shell-vars` warnings**: systemd expands `$VAR` only with `sh -c` or
   `Environment=`. Write `/bin/sh -c 'echo $PORT'` explicitly or fix the syntax.
5. **Re-run** and confirm `no findings`, then `systemd-analyze verify <unit>` and
   `systemctl daemon-reload` before reloading the service.

## Expected output

```
legacy.service: warn [relative-execstart] ExecStart is not an absolute path
legacy.service: error [no-workdir] relative ExecStart without WorkingDirectory
legacy.service: error [oneshot-restart] Type=oneshot with Restart=always restarts forever
legacy.service: warn [runs-as-root] User=root; run as a dedicated account if possible
legacy.service: warn [no-hardening] NoNewPrivileges= not set
legacy.service: warn [no-hardening] ProtectSystem= not set
legacy.service: warn [no-hardening] PrivateTmp= not set
legacy.service: warn [no-hardening] ProtectHome= not set
8 finding(s): 2 error(s), 6 warning(s)
```

Exit status: 0 when there are no errors (warnings allowed), 1 when errors exist (or
any warning with `--strict`), 2 on unreadable files.

## Worked example

`examples/worker.service` is fully declared and passes silently;
`examples/legacy.service` is a minimal oneshot with a relative ExecStart:

```bash
$ python3 scripts/systemd_unit_lint.py examples/worker.service examples/legacy.service
examples/legacy.service: warn [relative-execstart] ExecStart is not an absolute path
examples/legacy.service: error [no-workdir] relative ExecStart without WorkingDirectory
examples/legacy.service: error [oneshot-restart] Type=oneshot with Restart=always restarts forever
examples/legacy.service: warn [runs-as-root] User=root; run as a dedicated account if possible
examples/legacy.service: warn [no-hardening] NoNewPrivileges= not set
examples/legacy.service: warn [no-hardening] ProtectSystem= not set
examples/legacy.service: warn [no-hardening] PrivateTmp= not set
examples/legacy.service: warn [no-hardening] ProtectHome= not set
8 finding(s): 2 error(s), 6 warning(s)
```

The worker file has `User=sync`, `Restart=on-failure` and all four hardening flags,
so it produces no findings. For the legacy unit, either convert it to a `.timer` +
oneshot with `Restart=no`, or give it an absolute ExecStart, a user and hardening.

## Failure cases

- **Drop-in overrides** (`/etc/systemd/system/x.service.d/override.conf`) are not read;
  a unit that looks broken here may be fixed by a drop-in — run `systemctl cat` too.
- **Multi-line ExecStart** continuation lines (`\\`) are not joined; the first line is
  parsed and continuation is ignored.
- **Templates** (`foo@.service` with `%i`) are linted as written; `%` specifiers are
  accepted and `%`-prefixed ExecStart is not flagged as relative.
- **Shell variables**: detection is a simple `$` substring check, so a literal `$` in
  an argument can raise a false warn; `sh -c` anywhere in ExecStart suppresses it.
- **EnvironmentFile** existence, `WantedBy=`, and `[Install]` are not checked.
- **Hardening flags** are presence-only; a wrong value (`ProtectSystem=false`) passes.

## Verify

```bash
python3 scripts/systemd_unit_lint.py --self-test
```

Asserts a clean hardened unit yields no findings, the insecure oneshot yields
relative-execstart/no-workdir/oneshot-restart/runs-as-root/no-hardening, missing
`[Service]` is an error, parsing handles `=` in values, `$VAR` detection triggers
shell-vars, and rendering/empty-list behavior.
