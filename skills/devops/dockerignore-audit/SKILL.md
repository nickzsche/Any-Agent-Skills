---
name: dockerignore-audit
description: Use when a Docker build context may be shipping .git, .env, node_modules or keys because .dockerignore is missing or incomplete. Checks ignore rules against sensitive and heavy paths and shows which candidate files would be sent.
---

# Dockerignore Audit

A missing or incomplete `.dockerignore` sends `.git`, `.env`, keys and hundreds of
megabytes of `node_modules` to the Docker daemon on every build. This audits a
`.dockerignore` using Docker's pattern rules (comments, `!` negation, trailing slash,
`*`, `?`, `**`) and reports which sensitive paths stay in the build context.

## When to use

- Reviewing a repository before its first Docker build or CI setup.
- A build is slow or the image context is unexpectedly large.
- Hardening: ensuring `.env`, keys, `.git` and dependency folders are excluded.
- After adding a new framework folder (build output, caches) that should be ignored.

Not for: validating the Dockerfile itself (COPY paths, multi-stage), .gitignore
auditing, or actual build-context size measurement (`docker build` output shows that).

## Inputs

- Path to `.dockerignore`.
- Optional `--paths file`: one candidate path per line to test which would be sent in
  the build context.

Patterns follow Docker's practical rules: `foo` ignores `foo` at root and nested
directories; trailing `/` marks directory-only intent; `!pattern` re-includes for later
matching; `**` matches across directories; comments start with `#`.

## Steps

1. **Run the audit**:

   ```bash
   python3 scripts/dockerignore_audit.py .dockerignore --paths paths.txt
   ```

2. **Read the sensitive-path probes**: `.git`, `.env`, `.env.local`, `id_rsa`,
   `node_modules`, `__pycache__`. `INCLUDED` means it goes to the build daemon.
3. **Add missing patterns** to `.dockerignore`:
   ```
   .git
   .env
   .env.*
   id_rsa
   node_modules/
   **/__pycache__/
   ```
   Use `!` to re-include files you need (e.g. `!secrets/README.md`).
4. **Check the "would be sent" list** for the candidate paths and remove accidental
   inclusions (keys, dumps, large media).
5. **Re-run** until exit code 0 (all checked paths ignored); note exit 1 only means some
   tracked-path suggestions remain.
6. **Add the file to the repo** and confirm with `docker build` context output.

## Expected output

```
ignored   .git
INCLUDED  .env
INCLUDED  .env.local
INCLUDED  id_rsa
ignored   node_modules
ignored   __pycache__
not ignored (add to .dockerignore): .env, .env.local, id_rsa, .venv, venv, .pytest_cache, dist, build
would be sent to build:
  src/app.py
  .env
  secrets/README.md
```

## Worked example

`examples/.dockerignore` ignores `.git`, `node_modules/`, `*.log`, `secrets/` with a
negation `!secrets/README.md` and `**/__pycache__/`. Testing `examples/paths.txt`:

```bash
$ python3 scripts/dockerignore_audit.py examples/.dockerignore --paths examples/paths.txt
ignored   .git
INCLUDED  .env
INCLUDED  .env.local
INCLUDED  id_rsa
ignored   node_modules
ignored   __pycache__
not ignored (add to .dockerignore): .env, .env.local, id_rsa, .venv, venv, .pytest_cache, dist, build
would be sent to build:
  src/app.py
  .env
  secrets/README.md
```

`secrets/README.md` is correctly included via the negation while `secrets/prod.key` is
ignored. `.env` and `id_rsa` are still sent to the build — add them and re-run.

## Failure cases

- **Negation order**: later rules override earlier ones; `!secrets/README.md` must come
  after `secrets/`. Putting a negation before the ignore pattern has no effect.
- **`!` cannot re-include a file whose parent directory is excluded**: Docker does not
  descend into an ignored directory; exclude with a pattern that keeps the directory
  visible (e.g. `secrets/*` plus `!secrets/README.md`) if you need exceptions.
- **Pattern semantics differ subtly from .gitignore**: patterns are matched from the
  build context root; this script also matches slash-less patterns at any depth for
  practical safety, which may be stricter than Docker for edge cases.
- **Whitespace/comments**: only full-line `#` comments are stripped; inline `#` is
  treated as part of a filename.
- **`.dockerignore` itself** is always sent to the daemon; never put secrets in it.
- **No .dockerignore file** causes exit 2 on read; create one first or run against a
  template.
- **BuildKit-specific ignores** (named contexts) are not checked.

## Verify

```bash
python3 scripts/dockerignore_audit.py --self-test
```

Asserts `.git` and `node_modules/` matching, `*.log` at any depth, `secrets/` with
negated `secrets/README.md`, `**/__pycache__/`, that `.env` is reported not ignored,
and that the candidate path list keeps only expected paths.
