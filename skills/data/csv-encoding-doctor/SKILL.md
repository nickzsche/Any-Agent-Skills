---
name: csv-encoding-doctor
description: Use when a CSV arrives with broken accents, stray control characters, mis-sniffed delimiters or ragged rows, and you need to know what is wrong and get a clean copy. Detects encoding, repairs mojibake, and reports row/column faults before you load the file anywhere.
---

# CSV Encoding Doctor

Diagnose a CSV that *looks* fine but breaks in Excel, pandas or a database import. It
answers three questions with evidence: what encoding is the file really in, what text was
double-encoded, and where do the rows stop lining up.

## When to use

- `UnicodeDecodeError`, `latin-1` fallbacks, or `Ã¼`/`â€™` garbage in a column.
- A file opens correctly in one tool and corrupts in another (BOM present or missing).
- Rows load into fewer/more columns than the header has (`csv.Error: expected N fields`).
- Before importing into a database, warehouse or spreadsheet and you want a sanity gate.

Not for: huge (multi-GB) files — the script reads the whole file; for those, sample the head
with `--max-rows 200000`.

## Inputs

- One or more CSV paths.
- Optional: `--delimiter`, and `--fix` to write `<name>.fixed.csv` next to the original.

## Steps

1. Inspect every file without changing it:

   ```bash
   python3 scripts/csv_doctor.py data/*.csv
   ```

   The report gives: detected encoding (with BOM flag), whether the bytes decode as UTF-8,
   sneaky suspicious sequences, delimiter + column count, ragged rows with line numbers,
   and the share of cells that would be repaired by a mojibake fix.
2. If `MOJIBAKE` is reported, write repaired copies (UTF-8, no BOM, `\n` line endings):

   ```bash
   python3 scripts/csv_doctor.py data/export.csv --fix
   ```

   The script only repairs when round-tripping is lossless; otherwise it reports the cell
   count it refused to touch instead of mangling the data.
3. If ragged rows remain, fix them in the source system or quarantine those line numbers —
   do not let a loader pad them silently.
4. Re-run step 1 on the fixed file: `OK` on every check.

## Expected output

```
data/export.csv
  encoding      : cp1252 (not valid UTF-8)
  mojibake      : 3 repaired, 0 refused  'Ã¼rÃ¼n' -> 'ürün'
  delimiter     : ';'  columns: 7  rows: 120
  ragged rows   : line 88 (5 fields), line 92 (9 fields)
  verdict       : BROKEN
```

`verdict` is one of `OK`, `FIXABLE`, `BROKEN` (undecodable bytes or unfixable ragged rows).
Exit code 0 for OK/FIXABLE, 1 for BROKEN.

## Worked example

`examples/broken.csv` is a 4-row product list saved as cp1252 whose second data row was
double-encoded:

```bash
$ python3 scripts/csv_doctor.py examples/broken.csv
examples/broken.csv
  encoding      : cp1252 (not valid UTF-8)
  mojibake      : 1 repaired, 0 refused  'Ã¼rÃ¼n' -> 'ürün'
  delimiter     : ','  columns: 3  rows: 4
  verdict       : FIXABLE

$ python3 scripts/csv_doctor.py examples/broken.csv --fix
wrote examples/broken.fixed.csv (UTF-8, no BOM, LF)
examples/broken.csv
  encoding      : cp1252 (not valid UTF-8)
  mojibake      : 1 repaired, 0 refused  'Ã¼rÃ¼n' -> 'ürün'
  delimiter     : ','  columns: 3  rows: 4
  verdict       : FIXABLE

$ python3 scripts/csv_doctor.py examples/broken.fixed.csv
examples/broken.fixed.csv
  encoding      : utf-8
  delimiter     : ','  columns: 3  rows: 4
  verdict       : OK
```

## Failure cases

- **cp1252 vs latin-1 ambiguity.** Bytes 0x80–0x9F are undefined in latin-1 and valid in
  cp1252, so when both decode the script prefers cp1252 and says so. A file that is really
  latin-1 (ISO-8859-1) with those bytes present cannot be told apart — the report marks the
  guess as `low-confidence, verify a sample row`.
- **UTF-16 without BOM** decodes to NUL-riddled text. The script detects the NUL pattern and
  reports `likely utf-16le/be without BOM` instead of a mojibake guess.
- **Quoted newlines** make a naive line count wrong; the script counts records with Python's
  `csv` module, not `splitlines()`.
- **Delimiter sniffing** on a single-column file always fails; pass `--delimiter` explicitly.
- A "fix" that changes meaning is worse than none: if a repaired cell differs in length from
  the original by more than the encoded byte pattern predicts, the cell is left alone and
  counted under `refused`.

## Verify

```bash
python3 scripts/csv_doctor.py --self-test
```

Asserts: UTF-8 detection, BOM stripping, cp1252 fallback, mojibake repair produces the
expected string, ragged-row detection reports the right line numbers, and `--fix` output
re-checks as OK.
