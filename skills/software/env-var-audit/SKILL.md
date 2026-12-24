---
name: env-var-audit
description: Use when a project's environment variables are undocumented, inconsistently named, or when you need a trustworthy .env.example before shipping. Scans source files for env reads and diffs them against the documented example file.
---

# Env Var Audit

Find every environment variable a codebase reads, then compare that list to what
`.env.example` actually documents. The output is a machine-readable report plus an
optional regenerated example file.

## When to use

- Before a release, or after a new contributor "just added one more env var".
- A deploy fails with an undefined variable and you need the authoritative list.
- `.env.example` has drifted from reality (dead entries, missing entries).
- You are auditing for secrets leaked into example files.

Not for: runtime secret managers, Kubernetes `envFrom` manifests, or resolving values.

## Inputs

- Path to the repository (default: current directory).
- Optional: path to the documented file (default: `.env.example`).

## Steps

1. Run the scanner against the repo:

   ```bash
   python3 scripts/env_audit.py --root . --example .env.example
   ```

2. Read the report, in this order:
   - **MISSING from example** — code reads it, docs do not mention it. Add each one.
   - **UNUSED in example** — documented, no code reads it. Delete it (dead config rots).
   - **NON-EXAMPLE VALUE** — a real value was written where a placeholder belongs. Replace with `<placeholder>`.
3. Regenerate the example without touching real values:

   ```bash
   python3 scripts/env_audit.py --root . --write-example .env.example
   ```

   This rewrites only the variable names (values already in the file are preserved, never invented).
4. Re-run step 1; the MISSING and UNUSED lists must be empty.

## Expected output

A plain-text report (or `--json`):

```
DATABASE_URL                2 reads  documented app.py:3, app.py:8
STRIPE_SECRET_KEY           1 reads  documented app.py:4
clean: every env var is documented
```

(A clean run against `examples/sample_repo` after step 3; a drift run looks like the worked example below.)

Exit code 0 when everything is documented, 1 when the report has MISSING or UNUSED rows,
so it can gate a commit if you want it to.

## Worked example

`examples/sample_repo/` in this skill is a two-file Python project whose `.env.example`
documents `OLD_TIMEOUT` and misses `DATABASE_URL`:

```bash
$ python3 scripts/env_audit.py --root examples/sample_repo --example examples/sample_repo/.env.example
DATABASE_URL                2 reads  MISSING    app.py:3, app.py:8
STRIPE_SECRET_KEY           1 reads  MISSING    app.py:4
OLD_TIMEOUT                 0 reads  UNUSED     .env.example
```

Exit 1. Fix with `--write-example` (adds both placeholders, drops `OLD_TIMEOUT`), re-run:

```bash
$ python3 scripts/env_audit.py --root examples/sample_repo --example examples/sample_repo/.env.example
DATABASE_URL                2 reads  documented app.py:3, app.py:8
STRIPE_SECRET_KEY           1 reads  documented app.py:4
clean: every env var is documented
```

## Failure cases

- **Computed names** (`os.environ[f"{SERVICE}_URL"]`, `process.env[prefix + "_KEY"]`) are
  reported under `DYNAMIC` and cannot be fully resolved. List them by hand in `.env.example`
  and note the pattern in a comment; never invent the resolved names.
- **Shell scripts** produce false positives on `$PATH`, `$HOME`, `$1`. The scanner skips a
  small built-in allowlist; extend it with `--allow PATH,HOME` rather than editing code.
- **`.env.example` in a nested package** — pass `--example` explicitly; the script never
  guesses beyond the given path.
- Skips `.git`, `node_modules`, `venv`, `vendor`, `dist`, `build` by default (`--no-skip` disables).

## Verify

```bash
python3 scripts/env_audit.py --self-test
```

Asserts detection for Python/JS/Go patterns, that the report flags MISSING and UNUSED
correctly on the bundled sample, and that `--write-example` is idempotent.
