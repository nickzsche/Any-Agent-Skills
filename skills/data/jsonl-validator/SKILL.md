---
name: jsonl-validator
description: Use when validating JSON Lines files for parse errors and key coverage.
---

# JSONL Validator

Checks a `.jsonl` file line by line: does every line parse as a JSON object,
which lines fail and why (message + column), what keys appear and in how many
records, and whether required keys are present in every record. It is a quick
sanity pass before loading into a warehouse or an importer.

## When to use

- An ingest job fails somewhere in a 50k-line file and you need the bad lines.
- Before loading export data (logs, events, CRM dump) into a database.
- Checking that a schema change (dropped/renamed key) is consistent across all
  records.
- Confirming a file has no blank lines or trailing garbage.

Not for: JSON Schema validation, nested structure diffs (use json-shape-diff),
or line-delimited arrays (each line must be an object here).

## Inputs

- Path to the `.jsonl` file.
- Optional `--require id,email,total` — comma-separated keys that must appear
  in every record.

## Steps

1. Run `python3 scripts/jsonl_check.py data.jsonl` for a first pass.
2. Note the error lines; use `sed -n '3p' data.jsonl | head -c 300` to inspect
   the raw text around the reported column.
3. Re-run with `--require` for the keys downstream code depends on.
4. Fix the producer or filter the bad lines; re-run until exit code is 0.
5. Coverage counts show which optional keys are sparse — check those are not
   required by the loader.

## Expected output

```
lines            <count of non-blank lines>
valid            <parsed object lines>
errors           <count>
  line N: <message> (col C)
keys (K)         key1, key2, ...
  key1           seen/total
missing required key1, key2
```
The per-key block appears only when at least one record parsed; the missing
line only when a required key is absent from some record. Exit 1 on any error
or missing key.

## Worked example

`examples/orders.jsonl` has four lines, one missing a comma between fields:

```bash
$ python3 scripts/jsonl_check.py examples/orders.jsonl --require id,email,total
lines            4
valid            3
errors           1
  line 3: Expecting ',' delimiter (col 40)
keys (4)         coupon, email, id, total
  coupon           1/3
  email            3/3
  id               3/3
  total            3/3
```

Line 3 is the broken one (two fields run together). `coupon` appears in only 1
of 3 valid records, which is expected for an optional field; the required keys
are present in all valid records, so no `missing required` line is printed.

## Failure cases

- **Blank lines** are reported as errors (`line N: blank line`) and excluded
  from the line total; a trailing newline at end of file is not an error.
- **Non-object lines** (arrays, bare strings, numbers) are errors: `expected
  object, got list`.
- **Missing key on some records** only appears under `missing required` when
  the key was passed via `--require`; otherwise a low coverage count is just
  informational.
- **Duplicate keys within one object** are silently accepted by Python's JSON
  parser (last one wins); this tool does not detect them.
- **Byte-order mark** at file start makes line 1 fail to parse; strip it with
  `sed '1s/^\xEF\xBB\xBF//'` or re-export as UTF-8 without BOM.
- **Very large files** load fully into memory; for multi-GB files split first
  with `split -l 100000`.

## Verify

```bash
python3 scripts/jsonl_check.py --self-test
```

Asserts the parse-error case, key coverage counts, required-key detection,
non-object rejection, and blank-line reporting on inline fixtures. Prints
`self-test ok`.
