---
name: nginx-config-lint
description: Use when an nginx config passes nginx -t but routes wrong — location precedence, proxy_pass URI semantics, add_header inheritance, duplicate server_name.
---

# Nginx Config Lint

`nginx -t` checks syntax and file existence. It says nothing about routing: a regex
`location` placed before a longer prefix steals those requests, a `proxy_pass` with a
trailing slash rewrites the path while its sibling without one does not, and one
`add_header` inside a `location` silently drops every security header set on the
server block. This reads the config as text (no nginx binary) and names those traps
with the line that causes them.

## When to use

- A reverse proxy works for `/api/` but 404s for `/api/v2/`, or the wrong upstream
  receives a request. Check location precedence before touching the upstream.
- Security headers (HSTS, CSP, `X-Frame-Options`) are present on `/` but missing on
  one route. That route has its own `add_header`.
- A path reaches the backend with an unexpected prefix (`/api/api/users`) — mixed
  trailing slashes on `proxy_pass`.
- A new `server` block "does nothing" — another block already claims that
  `server_name` on that port.
- A blue/green or canary config uses `$variable` upstreams and fails at runtime with
  "no resolver defined".

Not for: syntax validation (`nginx -t` does that), TLS/cipher review, rate limiting,
`map` evaluation, or rewriting regexes for you. It reads one file; `include`d files
must be linted separately (pass each one).

## Inputs

- One nginx config file: a full `nginx.conf`, one `server` block, or a `conf.d/` drop-in.
- Optional `--json` for machine output (one object per finding).

## Steps

1. Run `nginx -t` first. This tool is not a syntax checker and may mis-parse a file
   that nginx rejects.

2. Lint the routing:

   ```bash
   python3 scripts/nginx_lint.py examples/api.conf
   ```

3. Read the findings by severity:
   - **regex-shadows-prefix** (high) — a regex `location` like `~ \.php$` also matches
     URIs under a longer plain prefix (`/api/index.php`). nginx picks the regex unless
     the prefix is declared `^~`. Fix: make the prefix `location ^~ /api/`, or narrow
     the regex so it cannot match under that prefix.
   - **regex-order** (medium) — regex locations are tested in file order and the first
     match wins. A broad regex above a narrow one makes the narrow one unreachable.
   - **proxy_pass-mixed-uri** (high) — `proxy_pass http://u/` replaces the matched
     location prefix with `/`; `proxy_pass http://u` forwards the original URI.
     Mixing both across sibling locations means the same request reaches the backend
     as two different paths. Pick one convention per server.
   - **proxy_pass-variable-no-resolver** (high) — a `$variable` host is resolved at
     request time, not at startup, so nginx needs a `resolver` directive or it returns
     502 on the first request.
   - **proxy_pass-uri-in-regex-location** (high) — nginx refuses to start; the message
     is easy to misread, so it is reported explicitly.
   - **add_header-shadowed** (medium) — `add_header` is inherited *only if the child
     block has none*. One `add_header` in a location removes all server-level
     headers there. Fix: repeat the security headers in that location, or move them
     to the `http` level and never use `add_header` in a child (use `more_set_headers`
     from headers-more if you need both).
   - **duplicate-server-name** (high) — two `server` blocks claim the same name on the
     same port; the first one wins and the second is dead config.

4. Fix in order: `high` first (routing wrong or server dead), then `medium` (headers
   or ordering). Re-run until `0 high`.

5. Verify by request, not by config: `curl -sI https://host/api/x` must show the
   security headers and hit the intended upstream (`$upstream_addr` in the log).

## Expected output

One line per finding, `L<line> [severity] rule: message`, then a count and the exit
code: 0 when no high finding, 1 when any high finding exists, 2 when the file cannot
be read. `medium` findings alone exit 0.

## Worked example

`examples/api.conf` is an API vhost that passes `nginx -t`:

```bash
$ python3 scripts/nginx_lint.py examples/api.conf
examples/api.conf: 7 finding(s)
  L9 [medium] add_header-shadowed: this location sets add_header, so the 2 add_header line(s) of the server block no longer apply here (HSTS/CSP vanish)
  L10 [high] proxy_pass-mixed-uri: some proxy_pass have a URI part (replace the location prefix) and some do not (forward the original URI); the same request path reaches the upstream as two different paths depending on the location
  L18 [medium] regex-order: regex L18 is tested before L22; first match wins
  L18 [high] regex-shadows-prefix: regex \.php$ (L18) also matches /api/index.php from prefix /api/ (L9); regex wins unless the prefix is ^~
  L18 [high] regex-shadows-prefix: regex \.php$ (L18) also matches /static/index.php from prefix /static/ (L14); regex wins unless the prefix is ^~
  L23 [high] proxy_pass-variable-no-resolver: proxy_pass 'http://$upstream_v2' uses a variable: nginx resolves it at request time and needs a `resolver` directive in this server/http block
  L29 [high] duplicate-server-name: server_name api.example.com on port 443 is already served by the server block at L4; this block is unreachable
5 high, 2 medium
```

What each finding means on this file:

- **L9** — `/api/` adds `X-Request-Id`, so `X-Frame-Options` and HSTS from the server
  block are *not sent* on `/api/*`. Repeat them inside the location.
- **L10** — `/api/` strips its prefix (`http://127.0.0.1:8080/`), `/static/` does not
  (`http://127.0.0.1:8080`). `/api/users` reaches the backend as `/users`; `/static/a.css`
  as `/static/a.css`. Decide which one the backend expects.
- **L18** — `~ \.php$` is a regex, so `/api/index.php` and `/static/index.php` go to
  port 9000, not to 8080. If the backend serves PHP under those prefixes, this is the
  routing bug. Make the prefixes `^~` or drop the regex.
- **L18 vs L22** — `\.php$` is tested before `^/api/v2/`, so `/api/v2/x.php` is sent to
  the PHP upstream. Move the narrow regex above the broad one.
- **L23** — `$upstream_v2` needs `resolver 1.1.1.1 valid=30s;` in this block or 502.
- **L29** — the second `server` block is dead: the first already owns
  `api.example.com:443`. Delete it or give it a different name.

## Failure cases

- **`include` is not followed.** Lint each included file; a `server` split across
  files is seen as two incomplete servers.
- **Regex probe is heuristic.** To decide whether a regex shadows a prefix the tool
  tests one representative URI under that prefix (`/index.php` for `php` patterns).
  A regex that matches other paths but not the probe is missed; read the regexes.
- **`if` blocks are parsed but not evaluated.** `if ($request_method = POST)` inside
  a location changes routing; the finding lines still point at the right place.
- **Variables in `server_name`** (`*.example.com`) are compared literally; two
  different wildcard names are not reported as duplicates even if they overlap.
- **Not a syntax checker.** An unbalanced brace is tolerated (the parser stops at the
  end of input); run `nginx -t` first.
- **Lua / `map` / `upstream` blocks** are not inspected beyond proxy_pass targets.

## Verify

```bash
python3 scripts/nginx_lint.py --self-test
```

Builds two server blocks in memory and asserts, from nginx's documented behaviour
(location precedence order, proxy_pass URI semantics, add_header inheritance, variable
resolution): the `\.php$` regex is flagged as shadowing `/api/`, the broad regex is
flagged as ordered before the narrow one, a location-level `add_header` is flagged as
dropping the server headers, a duplicate `server_name` on one port is flagged with the
line of the first owner, mixed trailing-slash `proxy_pass` is flagged, a variable
upstream without `resolver` is flagged, a URI part inside a regex location is flagged,
a clean config produces no high finding, an unbalanced brace does not crash, and a
missing file returns exit 2 with one `error:` line.
