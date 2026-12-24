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

- `compose`: path to the compose file (YAML or JSON).

## Steps

1. **Open** the compose file in the project root.
2. **Run**:

   ```bash
   python3 scripts/compose_healthcheck_audit.py compose.yaml
   ```

3. **Add** a healthcheck to every `MISSING` service and fix the listed reasons; rerun until all
   lines read `OK`.

## Expected output

```
web                      OK
db                       no start_period for a slow-starting image
cache                    MISSING: no healthcheck
```

Exit status: 0 when every service is OK, 1 when any is flagged, 2 on bad input.

## Worked example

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
```

```bash
$ python3 scripts/compose_healthcheck_audit.py examples/compose.yaml
web                      OK
db                       no start_period for a slow-starting image
cache                    MISSING: no healthcheck
$ echo $?
1
```

Add `start_period: 20s` to `db` and a `redis-cli ping` healthcheck to `cache`; the result is
three `OK` lines and exit 0.

## Failure cases

- **Slow-start detection is by image name**: `postgres`, `mysql`, `java`, `keycloak` and similar
  substrings trigger the `start_period` hint; a custom slow image with an unrelated name is not
  flagged.
- **`disable: true`**: counts as missing; that is intentional if the service is a one-shot job.
- **Interval over 60s**: flagged because `depends_on` waits at least one interval before the
  first check.
- **`wget` in tests**: many slim images lack it; the audit asks you to confirm.

## Verify

```bash
python3 scripts/compose_healthcheck_audit.py --self-test
```

Asserts a healthy service, the slow-start hint, a missing healthcheck, a long interval, and a
disabled healthcheck.
