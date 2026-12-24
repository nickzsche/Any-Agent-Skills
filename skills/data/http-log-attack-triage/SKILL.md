---
name: http-log-attack-triage
description: Use when triaging an access log for attack patterns with per-IP evidence and a triage table.
---

# HTTP Log Attack Triage

Reads a web server access log (combined/common format, one request per line) and
ranks IPs by suspicious request share: path traversal, SQLi probes, command
injection, scanner user agents, 4xx/5xx bursts. Prints a triage table and the
evidence lines behind every score. Stdlib only; nothing leaves the machine.

## When to use

- You have a server access log and want to know which IPs are attacking it.
- Deciding what to hand to a WAF blocklist or the abuse contact.
- Post-incident: which external IP hit what, in what order.

Not for: parsing WAF events, JSON logs (convert first), or attribution of the
attacker behind an IP.

## Inputs

- An access log file in combined or common format, e.g.
  `1.2.3.4 - - [24/Dec/2026:10:00:00 +0300] "GET / HTTP/1.1" 200 1234`.
- Optional flags to tune detection and output format.

## Steps

1. Copy the log off the busy server (read-only) before analysing.
2. Run the script on the log file.
3. Read the triage table top-down. `hits` counts matched attack patterns,
   `share` is hits / requests from that IP, `status` sums 4xx+5xx responses.
4. Open the evidence section for the top IPs and confirm the payload really is
   hostile before blocking — a scanner share of 100 % on 1 request is noise,
   a 40 % share on 500 requests is not.
5. Block the confirmed IPs at the edge (WAF / firewall), keep the evidence
   output as the incident record.

## Expected output

Per-IP lines: requests, hits (attack-pattern matches), share %, 4xx+5xx count,
verdict. Then the evidence lines (max 5 per IP) under a header per IP.

## Worked example

```bash
$ python3 scripts/triage.py examples/access.log
Triage table
IP              requests  hits  share% err4xx5xx  verdict
1.2.3.4                5     4    80.0         4  hostile
5.6.7.8                2     0     0.0         0  benign
1.2.3.4 evidence (max 5)
  GET /../../etc/passwd by 1.2.3.4 -> 404 [traversal]
  GET /index.php?id=1%20OR%201=1 by 1.2.3.4 -> 500 [sqli]
  GET /wp-login.php by 1.2.3.4 -> 404 [scanner-ua,probe-path]
  POST /?x=;cat%20/etc/passwd by 1.2.3.4 -> 403 [traversal,cmdi]
5.6.7.8 evidence (max 5)
```

The example log has one attacker (1.2.3.4: 4 of 5 requests hit attack
patterns, 80 % share → `hostile`) and one benign visitor (5.6.7.8). The
evidence lines show exactly which request triggered which tag, so the block
decision has a record behind it.

## Failure cases

- **Non-access-log input** (app logs, JSON) yields `0 parseable lines` and
  exit code 1 — convert to combined format first.
- **A single scanner request from an IP** scores a high share but low hit
  count; the verdict stays `review` under 3 hits, so check `requests` before
  blocking an IP on one bad probe.
- **Reverse proxy in front of the server** makes every request appear from
  the proxy IP; the proxy's own access log holds the real client IP — use
  that log instead.
- **Legitimate paths containing `or 1=1` in a query string** (e.g. a search
  box) are tagged `sqli`; the pattern is a triage aid, not proof — read the
  evidence lines before blocking.

## Verify

```bash
python3 scripts/triage.py --self-test
```

Checks the attack-pattern set on known hostile and benign lines, the triage
table ordering and verdicts, and that a benign-only line is never tagged.
