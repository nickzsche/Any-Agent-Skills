---
name: csv-delimiter-sniff
description: Use when a CSV won't parse and you need its delimiter, encoding and ragged rows.
---

# CSV Delimiter Sniff

Detects a CSV file's delimiter (comma, semicolon, tab, pipe), encoding, quote
character and column count, then lists rows whose width differs from the
header. It does not repair the file or infer column types — it tells you why
the parser is failing.

## When to use

- A spreadsheet export from a European locale loads as one giant column.
- A file "looks fine" but `pandas.read_csv` produces NaNs everywhere.
- Checking a hand-edited file for a missing or extra comma on a few lines.

Not for: fixed-width files, multi-line quoted fields spanning records, or
files with more than one plausible delimiter in every line.

## Inputs

- `--file` path to the CSV (read as bytes; encoding is auto-detected from
  UTF-8 BOM, UTF-8, CP1252, Latin-1).
- Optional `--json`.

## Steps

1. Run the script on the file before writing any parsing code.
2. Pass the reported delimiter and encoding to your loader
   (`sep=';'`, `encoding='cp1252'`).
3. If `ragged rows` is non-zero, open the listed line numbers and fix them or
   drop them with `on_bad_lines`.
4. If the script reports `no delimiter found`, the file is single-column or
   fixed-width; inspect the first lines directly.

## Expected output

Encoding, delimiter, quote character, column count, data row count, header
names, and ragged row numbers (1-based, header is row 1).

## Worked example

```bash
$ python3 scripts/csv_sniff.py --file examples/export.csv
encoding       utf-8
delimiter      ;
quote          "
columns        4
data rows      3
header         id, name, amount, note
ragged rows    1 (first: [3])
```

The file is semicolon-delimited with four columns; the third data row
(`2;Defter;7.25`, row 3) has no `note` value, so it is one field short. Load
it with `sep=';'` and either append an empty `;` to that row or read it with
`on_bad_lines`.

## Failure cases

- **Single-column file** raises `ValueError` (`no delimiter found`) — nothing
  to split on.
- **Mixed delimiters**: a comma-separated file with commas inside unquoted
  text is read as extra columns; the ragged-row list exposes it.
- **Encoding**: the detector tries UTF-8 first, so a CP1252 file with bytes
  that happen to be valid UTF-8 is decoded as UTF-8 and shows mojibake in the
  header. Pass the right encoding to your loader manually in that case.
- **Only the first 20 non-empty lines** are used to pick the delimiter; a
  delimiter that appears only later in the file is missed.

## Verify

```bash
python3 scripts/csv_sniff.py --self-test
```

Checks a semicolon file → `;` with 3 columns and 2 data rows, a tab file →
`TAB`, a ragged file → row 2 flagged, and rejection of a single-column file.
