---
name: compose-healthcheck-audit
description: Use when a docker-compose file has services without healthchecks or with intervals and start periods that will never report unhealthy, and you want them listed.
---

# Compose Healthcheck Audit

Reads a compose file and prints one line per service: `OK`, `MISSING`, or the reason the
healthcheck is weak. Catches services that can never report unhealthy and slow starters that
will flap during boot.

## When to use

- Before adding `depends_on: condition: service_healthy` to a compose stack.
- Reviewing a compose file inherited from another team.
- Diagnosing a stack that reports healthy while the app inside is still booting.

Not for: Kubernetes probes, Dockerfile `HEALTHCHECK` instructions, or runtime status (`docker ps`).

## Inputs

- The resolved compose file as JSON, written by `docker compose config --format json`.
  Resolving applies anchors, `extends`, override files and `.env`, so the audit sees what
  Docker will run. It needs the Docker CLI but no running containers or daemon.

## Steps

1. **Resolve** the compose file from the project root:

   ```bash
   docker compose config --format json > compose.json
   ```

   This file contains the values from `.env`, including passwords. Do not commit it.

2. **Run**:

   ```bash
   python3 scripts/compose_healthcheck_audit.py compose.json
   ```

3. **Add** a healthcheck to every `MISSING` service and fix the listed reasons; repeat both
   steps until all lines read `OK`.

## Expected output

One line per service with `OK`, `MISSING`, or the reasons it was flagged.

Exit status: 0 when every service is OK, 1 when any is flagged, 2 on bad input.

## Worked example

`examples/compose.yaml`:

```yaml
services:
  web:
    image: nginx
    healthcheck: { test: ["CMD", "curl", "-f", "http://localhost"], interval: 30s }
  db:
    image: postgres:16
    healthcheck: { test: ["CMD-SHELL", "pg_isready"], interval: 30s }
  cache:
    image: redis
  worker:
    image: ghcr.io/example/worker
    healthcheck: { test: ["CMD", "true"], interval: 2m }
```

`examples/compose.json` is that file after step 1:

```bash
$ python3 scripts/compose_healthcheck_audit.py examples/compose.json
cache                   MISSING: no healthcheck
db                      no start_period for a slow-starting image
web                     OK
worker                  interval 2m0s > 60s
$ echo $?
1
```

Add `start_period: 20s` to `db`, a `redis-cli ping` healthcheck to `cache`, and lower the
`worker` interval to 30s; the result is four `OK` lines and exit 0. Compose rewrote `2m` as
`2m0s`.

## Failure cases

- **`not JSON`**: the YAML file was passed directly. Run step 1 first.
- **`docker compose config` fails** with `required variable ... is missing`: create the `.env`
  file, or set a dummy value for the check: `VAR=x docker compose config --format json`.
- **Service missing from the result**: it belongs to a profile. Add `--profile <name>` to the
  `docker compose` command.
- **Slow-start detection is by image name**: `postgres`, `mysql`, `java`, `keycloak` and similar
  substrings trigger the `start_period` hint; a custom slow image with an unrelated name is not
  flagged.
- **`disable: true` or `test: ["NONE"]`**: counts as missing; that is intentional if the service is a one-shot job.
- **Interval over 60s**: flagged because `depends_on` waits at least one interval before the
  first check.
- **`wget` in tests**: many slim images lack it; the audit asks you to confirm.

## Verify

```bash
python3 scripts/compose_healthcheck_audit.py --self-test
```

Asserts a healthy service, the slow-start hint, a missing or disabled healthcheck, and
durations such as `2m0s`. After fixing the file, `docker compose up -d --wait` must return 0;
it waits until every service with a healthcheck is healthy.
