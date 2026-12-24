---
name: email-auth-record-check
description: Use when a domain's SPF, DMARC and MX records need checking after a mail provider change, when mail lands in spam or fails SPF with permerror, or when you need to know whether the domain can be spoofed.
---

# Email Auth Record Check

Audits SPF, DMARC and MX records from saved `dig` output. It follows every SPF `include`
and `redirect` found in that output, because the limit of 10 DNS lookups (RFC 7208) covers
the whole tree. A record with four mechanisms can already be over the limit, and
receivers then return `permerror` for all mail.

## When to use

- After adding a mail provider: confirm SPF is still within 10 lookups.
- Diagnosing `spf=permerror` or `dmarc=fail` in an `Authentication-Results` header.
- Checking whether a DMARC policy blocks spoofing or only monitors it.
- Reviewing the mail records of a domain you are taking over.

Not for: DKIM (you need the selector name from a real message header), blocklists, reverse
DNS, BIMI or MTA-STS. The script itself never queries DNS.

## Inputs

- `--file FILE` (or `-` for stdin) with `dig +noall +answer` output. `dig +short` output
  also works, but it has no names, so includes cannot be expanded.
- `--domain NAME` when the file covers more than one domain. The default comes from the
  `_dmarc.` name in the file.
- `--spf "..."` and `--dmarc "..."` to check a draft record before publishing it.
- `--json` for machine output.

## Steps

1. Save the domain's own records:

   ```bash
   D=example.com; F=/tmp/mail-dns.txt
   { dig +noall +answer TXT $D; dig +noall +answer MX $D
     dig +noall +answer TXT _dmarc.$D; } > $F
   ```

2. Run `python3 scripts/email_auth_check.py --file $F --domain $D`. If it prints
   `not in input: <names>`, the lookup count is only a minimum. Fetch those names and run
   it again until the line disappears (usually two or three passes):

   ```bash
   for n in _spf.mail.example crm.example; do dig +noall +answer TXT $n; done >> $F
   ```

3. Fix SPF first. To get under 10 lookups, remove providers you no longer use, then
   replace `a` and `mx` with `ip4:`/`ip6:`, then move bulk mail to a subdomain with its own
   SPF record. End the record with `~all` or `-all`.
4. Fix DMARC. With `p=none`, publish `rua=` first and read the reports until every
   legitimate sender passes. Then move to `quarantine`, then `reject`.
5. Check the draft with `--spf`/`--dmarc`, publish it, wait for the old TTL to pass, and
   repeat from step 1.

## Expected output

The SPF record with its lookup count, the DMARC record, the MX hosts, and a
problem list. Exit status 0 when clean, 1 when there are problems, 2 on bad input.

## Worked example

```bash
$ python3 scripts/email_auth_check.py --file examples/dig.txt
Email authentication audit (example.com)
SPF    v=spf1 a mx include:_spf.mail.example include:crm.example ~all
       11 of 10 DNS lookups
DMARC  v=DMARC1; p=reject; sp=none; rua=mailto:dmarc@example.com
MX     10 mx1.mail.example.
problems: 2
  - SPF: 11 DNS lookups, limit is 10 (permerror)
  - DMARC: sp=none leaves subdomains unprotected although p=reject
$ echo $?
1
```

The top-level record costs 4 lookups (`a`, `mx`, two includes). `_spf.mail.example` adds 3
and `crm.example` adds 4 (`mx`, two includes, and an `a:` inside `s1`), so the total is 11.
The DMARC record is reached through a CNAME, and `sp=none` cancels the strict policy for
every subdomain.

With `dig +short` lines only, the count is a minimum:

```bash
$ python3 scripts/email_auth_check.py --file examples/records.txt
Email authentication audit (unnamed records)
SPF    v=spf1 include:_spf.google.com include:sendgrid.net ip4:203.0.113.10 ~all
       at least 2 of 10 DNS lookups
       not in input: _spf.google.com, sendgrid.net
DMARC  v=DMARC1; p=none
MX     not in input
problems: 2
  - DMARC: p=none only monitors, spoofed mail is still delivered
  - DMARC: no rua= address, so no aggregate reports
```

## Failure cases

- **`not in input` never disappears**: that name has no TXT record (a retired provider) or
  contains a macro such as `%{i}`. Query it with `dig TXT <name>`. If it does not exist,
  remove the include, because receivers treat it as `permerror`.
- **`2 SPF records`**: usually a provider's setup guide was followed without merging. Put
  all mechanisms in one record; never publish a second `v=spf1`.
- **`no DMARC record` on a subdomain**: receivers fall back to the organisational domain.
  Check `_dmarc.<parent domain>` before publishing a new record.
- **Domain sends no mail**: the correct records are `v=spf1 -all`, `v=DMARC1; p=reject` and
  a null MX (`0 .`). The missing `rua=` warning can be ignored there.
- **Clean report but mail still fails DMARC**: SPF passes for the envelope sender, which is
  often the provider's domain. DMARC needs the `From:` domain to align through SPF or DKIM.
  Check `Authentication-Results` in a received message.
- **`dig` returns nothing for a large TXT set**: the UDP answer was truncated and TCP port
  53 is blocked. Try `dig +tcp` or another resolver with `@1.1.1.1`.

## Verify

```bash
python3 scripts/email_auth_check.py --self-test
```

It checks nested include counting, the 10 and 11 lookup boundary, include loops, hosts
whose names end in "all", duplicate records, `sp=` inheritance, split TXT strings and
CNAMEs. After publishing, send a message to an outside mailbox and confirm that
`Authentication-Results` shows `spf=pass` and `dmarc=pass`.
