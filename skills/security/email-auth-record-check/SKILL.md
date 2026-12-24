---
name: email-auth-record-check
description: Use when a domain's SPF or DMARC TXT records need an audit for spoofing gaps.
---

# Email Auth Record Check

Parses raw SPF and DMARC TXT record strings and reports structural problems:
lookup-count overflow, permissive `+all`, unenforced `p=none`, missing reporting
address, and missing subdomain policy. It audits the record text only — it does
not query DNS, validate DKIM keys, or test live mail delivery.

## When to use

- Reviewing a domain's SPF/DMARC records before or after a mail migration.
- Diagnosing why mail from a new provider is failing SPF alignment.
- Checking whether a DMARC policy actually blocks spoofing or only monitors.
- Pre-onboarding due diligence for a client domain.

Not for: verifying DKIM signing (use the provider's selector lookup),
To fetch A/MX/SPF/DMARC live from DNS first, use `dns-mail-audit`; this skill only audits
record text you already have.
BIMI/MTA-STS, or checking DNS propagation. Feed it records you obtained with
`dig TXT _dmarc.example.com +short` / `dig TXT example.com +short`.

## Inputs

- `--file` with one TXT record per line (quoted dig output is fine), or
- `--spf "v=spf1 ..."` and/or `--dmarc "v=DMARC1; ..."` strings directly.
- Optional `--json`.

## Steps

1. Collect the records: SPF from the apex TXT set, DMARC from
   `_dmarc.<domain>`.
2. Run the script against the file or pass the strings inline.
3. Fix SPF first: keep total DNS-lookup mechanisms (`include`, `a`, `mx`,
   `ptr`, `exists`, `redirect`) at or under 10, and end with `~all` or `-all`,
   never bare `all`/`+all`.
4. Fix DMARC: move `p` from `none` to `quarantine` then `reject`, add `rua=`
   for aggregate reports, and set `sp=` so subdomains do not silently inherit a
   lax policy.
5. Re-run until `problems: 0`.

## Expected output

Three blocks: SPF presence with lookup count and record, DMARC presence with
policy and record, then a numbered `problems` list with one line per finding.
Exit code 1 when any problem exists, 0 when clean.

## Worked example

```bash
$ python3 scripts/email_auth_check.py --file examples/records.txt
Email authentication audit
SPF    found (2 DNS lookups)
  record: v=spf1 include:_spf.google.com include:sendgrid.net ip4:203.0.113.10 ~all
DMARC  found (policy none)
  record: v=DMARC1; p=none
problems: 3
  - DMARC: p=none monitors only, does not block spoofing
  - DMARC: no rua= aggregate reporting address
  - DMARC: no sp= so subdomains inherit p=none
```

The SPF record is healthy (2 lookups, `~all`); the DMARC record is in
monitor-only mode with no reporting address and no subdomain policy.

## Failure cases

- **CNAME or multiple SPF records**: the script only sees what you paste; two
  `v=spf1` records are an SPF failure in DNS, and the script uses the first.
- **Macro or modifier syntax** (`exists:%{i}...`, `exp=`) is counted as a
  lookup mechanism only by its leading keyword, so unusual forms may miscount.
- **Missing record entirely** is reported as `MISSING` with a problem, not an
  error exit — that is intentional.
- **DKIM is out of scope**: a clean report does not mean mail authenticates.
  Check DKIM selectors separately.
- **Policy below 100%**: `pct=50` is flagged; publish `pct=100` (or omit) once
  confident.

## Verify

```bash
python3 scripts/email_auth_check.py --self-test
```

The self-test checks a clean SPF/DMARC pair, detection of `+all`, the >10
lookup rule, DMARC `p=none` and missing `rua=`, and quoted dig output parsing.
Confirm exit code 1 on the sample file and 0 on a fixed record.
