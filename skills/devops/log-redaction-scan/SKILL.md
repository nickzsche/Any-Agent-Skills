---
name: log-redaction-scan
description: Use when sharing a log or debug file and it may contain emails, card numbers, tokens or internal IPs.
---

# Log Redaction Scan

Scans a text or log file for personal and credential data — emails, Luhn-valid
card numbers, JWTs, API keys, bearer tokens and IPv4 addresses — and prints
masked previews with line numbers so you can redact before sharing. It reports
findings; it does not rewrite the file.

## When to use

- Before attaching a log to a ticket, a vendor support request or a public
  issue.
- After a bug report draft pastes a stack trace inside which a request header
  or user record leaked.
- A quick pre-commit or pre-upload gate on debug dumps.
- Checking whether an anonymised sample still contains identifiers.

Not for: redaction itself (use your editor or `sed` after reviewing), binary
files, encrypted archives, or scanning a live stream. Patterns cover common
formats only; custom internal tokens will be missed.

## Inputs

- A text file (log, JSON, stack trace, CSV-as-text).
- `--json` for structured findings.

Detected kinds: `jwt`, `api_key` (sk-/pk-/rk-), `github_token` (`ghp_` etc.),
`aws_key` (`AKIA...`), `slack_token` (`xox?-`), `bearer`, `email`, `card`
(Luhn-checked, 13–19 digits, spaces/dashes allowed), `ipv4` (octets 0–255).

## Steps

1. Run the scanner on the file:
   `python3 scripts/redaction_scan.py app.log`.
2. Review each line in the report. The masked value shows enough to locate the
   spot in the file without printing the secret into your terminal history.
3. Open the file at the reported lines and replace each value with a
   placeholder (`[EMAIL]`, `[CARD]`, `[TOKEN]`, `[IP]`) or a consistent fake
   ID per value if correlation matters.
4. Re-run until the report shows `0 finding(s) in ...` and exits 0.
5. Exit code 1 means findings remain, so it can gate a release artifact.

## Expected output

One line per finding: `line N  kind  masked-value`, followed by
`N finding(s) in <path>`. JSON returns `findings` (with `line`, `kind`,
`match`, `masked`) and `count`.

## Worked example

`examples/sample.log` has an email and IP on line 1, a test card on line 2, a
token on line 3 and a 16-digit order number on line 4 that is not Luhn-valid:

```bash
$ python3 scripts/redaction_scan.py examples/sample.log
line 1     email        a***@example.com
line 1     ipv4         19***10
line 2     card         4111********1111
line 3     jwt          ey***yz
4 finding(s) in examples/sample.log
```

The order number is not reported because it fails the Luhn checksum, which is
what keeps random IDs out of the card results. Exit code is 1; redacting those
four spots yields 0 findings and exit 0. (The JWT match in the JSON `match`
field is the full raw string — do not paste `--json` output into a ticket
without redacting it.)

## Failure cases

- **Random numeric IDs** that happen to pass Luhn (about 1 in 10 for 16-digit
  numbers) are reported as cards; review before assuming a breach.
- **Emails split across lines** or obfuscated (`alice at example dot com`) are
  not detected.
- **Base64/binary payloads**: only the textual patterns are matched; add
  custom regexes in `PATTERNS` if your stack uses another token format.
- **IPv6 addresses** are not matched.
- **Very short secrets** (under the pattern length minimums) are missed.
- A missing file exits 2; an empty file prints 0 findings and exits 0.

## Verify

```bash
python3 scripts/redaction_scan.py --self-test
```

The self-test feeds sample lines containing each pattern plus one
Luhn-invalid 16-digit number, asserts one finding per kind, checks the masking
format and that the non-card number is ignored, and confirms a clean line
produces no findings.
