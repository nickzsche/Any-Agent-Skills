---
name: regex-backtracking-check
description: Use when a regex from a user, config, log-parser or validator may hang on hostile input. Checks patterns for catastrophic backtracking shapes and probes them under a timeout.
---

# Regex Backtracking Check

A regex that runs in microseconds on normal input can take hours on a crafted string
if it has nested quantifiers or ambiguous alternation. This checks patterns before
they go into a request path: static shape analysis plus a short timed probe.

## When to use

- Reviewing a regex that will run on untrusted input (form validation, URL routing,
  log parsing, search filters).
- A request handler or linter has timed out and a regex is the suspect.
- Translating a PCRE/JS pattern into Python or another backtracking engine.
- Before accepting a user-supplied pattern field.

Not for: ReDoS in linear-time engines with no backtracking (RE2, Rust regex, Go regexp),
or full formal equivalence checks. It flags shapes, not every pathological pattern.

## Inputs

- One or more regex patterns inline, or a text file with one pattern per line
  (`name: pattern` is accepted; `#` comments are ignored).
- Python 3.8+ (stdlib only). The timeout probe uses `signal.setitimer`, so on
  platforms without POSIX signals run with `--no-probe`.

## Steps

1. **Collect the patterns** into a file, one per line:

   ```bash
   python3 scripts/redos_check.py --file examples/patterns.txt
   ```

2. **Read the verdicts.** `RISK` means a risky shape was found statically or the probe
   timed out. Exit code is 1 if any pattern is risky.
3. **Fix the risky shape**:
   - Nested unbounded quantifier `(a+)+`, `(.+)+`: make the inner quantifier bounded
     (`a{1,5}`) or flatten the pattern (`a+`). If you meant "one or more of a group",
     move the quantifier inside: `(ab)+` instead of `(a+b?)+`.
   - Ambiguous alternation `(a|aa)+`, `(a|a)+`: factor common prefixes (`a(a?)+` is
     worse — rewrite to `a+`), or order alternatives longest-first and make one branch
     exclusive.
   - Adjacent overlapping quantifiers `\w+\w+`, `.*.*`: collapse to one quantifier, or
     separate with a literal anchor (`\w+\s+\w+`).
4. **Re-run until exit code 0.** Then keep the pattern and add the worst-case string
   from the probe (`'a'*24 + '!'`) as a unit-test input.
5. **If the engine is not Python**, the static flags still apply to PCRE/JS backtracking
   engines; the probe reflects Python's engine, so re-test in the target runtime.

## Expected output

```
ok    ^\w+@\w+\.\w+$  -- no risky shape
ok    ^[a-z0-9-]+$  -- no risky shape
RISK  (a+)+$  -- nested unbounded quantifier; probe timed out on adversarial input [probe: timeout]
RISK  \w+\w+$  -- overlapping adjacent quantifiers
4 patterns checked, 2 risky
```

## Worked example

`examples/patterns.txt` contains an email regex, a slug regex, `(a+)+$` and `\w+\w+$`:

```bash
$ python3 scripts/redos_check.py --file examples/patterns.txt
ok    ^\w+@\w+\.\w+$  -- no risky shape
ok    ^[a-z0-9-]+$  -- no risky shape
RISK  (a+)+$  -- nested unbounded quantifier; probe timed out on adversarial input [probe: timeout]
RISK  \w+\w+$  -- overlapping adjacent quantifiers
4 patterns checked, 2 risky
```

`(a+)+$` becomes `a+$`; `\w+\w+$` becomes `\w+$`. Both are then clean.

## Failure cases

- **Timeout probe false negatives**: a backtracking pattern might need a different
  trigger string than the generic `a`/`ab`/`0` probes. Static findings still stand; add
  a probe string built from the pattern's own literal characters if in doubt.
- **Valid patterns flagged statically**: `(a|ab)+` may be safe for your bounded input,
  and a `.*.*` inside a one-char check is harmless. Treat `RISK` as a prompt to look,
  not proof of a vulnerability — but fix it unless the input length is hard-capped.
- **Lookarounds and backreferences** are not modeled; the static analysis only covers
  groups, atoms and quantifiers. Use the probe (`--no-probe` off) for those.
- **Linear-time engines** (Go, Rust `regex`, RE2) cannot exhibit this class of ReDoS.
  Do not report these patterns as a problem there.
- **`--no-probe` on Windows**: `signal.SIGALRM` is absent there; the script degrades to
  static analysis, which is still useful.

## Verify

```bash
python3 scripts/redos_check.py --self-test
```

Asserts static findings for `(a+)+$`, `(a|a)+$`, `(a|ab)+$`, `(.+)+x`, `\w+\w+`,
`.*.*x`; no findings for anchored email/slug/date patterns; the probe times out on
`(a+)+$` and returns ok on `^[a-z]+$`.
