---
name: dns-mail-audit
description: Use when a domain sends or receives email and you need its A, MX, SPF and DMARC records checked for gaps and consistency from one command.
---

# DNS Mail Audit

Collects the A / AAAA addresses, MX, TXT, SPF and DMARC records for a domain
and flags the common gaps: MX without an address record, no SPF on a
mail-sending domain, no DMARC record. It reports what is published; it does
not send test mail or check DKIM selectors you have not named.

## When to use

- After migrating a mail provider, confirm MX, SPF and DMARC all moved.
- Before enabling a new domain for outbound mail.
- Checking why a client's messages land in spam.

Not for: full deliverability diagnosis (blacklists, DKIM, reverse DNS) or
To audit SPF/DMARC records you already fetched with `dig` (no network), use `email-auth-record-check`;
this skill does the live DNS lookups itself.
monitoring over time — use a dedicated checker for that.

## Inputs

A domain name. A / AAAA use the system resolver (`socket`); MX, TXT, SPF and
DMARC need the optional `dnspython` package — without it those lookups are
skipped and a warning is printed. `--json` for machine output.

## Steps

1. Install the optional dependency if you want mail records:
   `pip install dnspython`.
2. Run `python3 scripts/dns_mail_audit.py example.com`.
3. Fix every `!` line: publish SPF (`v=spf1 ...`) and a DMARC record at
   `_dmarc.example.com`, and make sure the MX host resolves.
4. Re-run until no warnings remain.

## Expected output

A block listing A, AAAA, MX, TXT, SPF and DMARC, followed by `!` warnings.

## Worked example

```bash
$ python3 scripts/dns_mail_audit.py github.com
github.com
  A     140.82.121.4
  AAAA  -
  MX    -
  TXT   -
  SPF   -
  DMARC -
  ! no DMARC record at _dmarc.github.com
  ! dnspython not installed: TXT/MX/DMARC lookups skipped (pip install dnspython)
```

Only the A record was fetched because `dnspython` was missing; the second
warning tells you to install it before trusting the empty TXT/MX lines.

## Failure cases

- **dnspython missing**: MX/TXT/DMARC are silently empty except for the
   warning — do not read that as "no records".
- **Domain does not resolve**: every list is empty; check spelling.
- **DMARC at the organisational domain**: a subdomain can inherit the parent's
   record via `sp=` — this tool only checks `_dmarc.<domain>`.
- **SPF in a nested include** (`include:_spf.provider.com`) is reported as the
   top-level record only; the includes are not expanded.

## Verify

```bash
python3 scripts/dns_mail_audit.py --self-test
```

The self-test uses a fake resolver to check SPF and DMARC extraction and the
no-address and no-DMARC warnings. It makes no network calls.
