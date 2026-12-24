---
name: lockfile-drift-check
description: Use when you need to know whether a dependency lockfile is in sync with its manifest before a build, so you catch stale pins and undeclared dependencies rather than discovering them in CI.
---

# Lockfile Drift Check

Compares a dependency lockfile against its manifest and reports the packages whose pinned
versions differ from what the manifest asks for. Catches stale pins after a manifest edit
that was never re-locked, and packages present in the lockfile but missing from the manifest.

## When to use

- Before committing, after editing `requirements.txt`, `package.json` or `pyproject.toml`.
- Reviewing a PR that bumps one dependency but forgets to regenerate the lockfile.
- Auditing a vendored project whose install step is "just run it and see".

Not for: resolving version conflicts (run the real resolver), or security advisories.

## Inputs

- `--manifest`: path to the manifest (`requirements.txt`, `pyproject.toml` or `package.json`).
- `--lockfile`: path to the lockfile (`requirements.lock`, `package-lock.json`, `poetry.lock`).

## Steps

1. **Collect** the manifest and lockfile from the project root.
2. **Run**:

   ```bash
   python3 scripts/lockfile_drift.py --manifest examples/requirements.txt --lockfile examples/requirements.lock
   ```

3. **Fix** each reported package: re-lock (`pip-compile`, `npm install`, `poetry lock`) or
   pin the manifest entry to the lockfile version.
4. **Rerun** until it prints `No drift` and exits 0.

## Expected output

```
3 pinned in lockfile
Drift (1):
  requests: manifest ==2.31.0, lockfile 2.32.4
Lockfile-only (1): urllib3
```

Exit status: 0 in sync, 1 drift, 2 bad input (missing file, empty lockfile).

## Worked example

Manifest asks for `requests==2.31.0`, lockfile has `2.32.4`:

```bash
$ python3 scripts/lockfile_drift.py --manifest examples/requirements.txt --lockfile examples/requirements.lock
3 pinned in lockfile
Drift (1):
  requests: manifest ==2.31.0, lockfile 2.32.4
Lockfile-only (1): urllib3
$ echo $?
1
```

Pin the manifest to `==2.32.4` and the result is `No drift`, exit 0.

## Failure cases

- **Ranges are never drift**: `>=13.0` only declares a floor; only exact `==` pins are
  compared. Use your package manager to check whether the locked version satisfies the range.
- **Lockfile-only packages** (`urllib3` above) are transitive dependencies; they are listed
  for information and do not affect the exit status.
- **Extras and markers**: `requests[socks]==2.31.0 ; python_version < "3.11"` compares on the
  name and version only; extras and environment markers are ignored.
- **Missing lockfile or empty lockfile**: exit 2.
- **Unpinned manifest**: a manifest entry with no version (`flask`) never counts as drift.

## Verify

```bash
python3 scripts/lockfile_drift.py --self-test
```

Asserts drift on a version mismatch, no drift when pins match, no drift for an unpinned
manifest entry, and a lockfile-only package being reported.
