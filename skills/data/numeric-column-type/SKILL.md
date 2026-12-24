---
name: numeric-column-type
description: Use when a column of raw numeric strings must be classified as integer, float or big-integer before loading into a typed schema.
---

# Numeric Column Type

Reads numeric values (one per line) and reports whether the column is integer,
float or big-integer, plus the maximum decimal scale and the value range. It
does not pick a database-specific type name — map `float` + scale to your
engine's DECIMAL(p, s) yourself.

## When to use

- Loading a text export into a typed table and the column type is unclear.
- Deciding whether a money column needs DECIMAL rather than FLOAT.
- Checking an "integer" column for stray decimals before an INT cast.

Not for: date or boolean detection, or locale-formatted numbers with thousands
separators (`1.234,56`) — normalise first.

## Inputs

- File with one value per line, or stdin.
- `--max-int` largest value treated as a safe integer, default 1e15.
- Optional `--json`.

## Steps

1. Extract the column as plain text, one value per line.
2. Run the script on the file.
3. If `type float`, read `max scale` — that is the `s` in DECIMAL(p, s).
4. If `unparseable` is non-zero, inspect those lines before loading.

## Expected output

Value count, type, max decimal scale, unparseable count, and the min..max range.

## Worked example

```bash
$ python3 scripts/numeric_scale.py examples/amounts.txt
5 values | type float | max scale 2 | unparseable 1
range 0.05 .. 100
```

Five of six lines parsed as numbers; two of them carry two decimals, so the
column is a float with scale 2 — a DECIMAL(p, 2) in a typed schema. The line
`abc` failed to parse and needs a look before loading.

## Failure cases

- **Unparseable values** (`abc`, empty-ish text) are counted, not rejected; a
  high count means the column is not numeric.
- **Locale decimal commas** count as unparseable; convert first.
- **Values beyond `--max-int`** without decimals are classed `big-integer`,
  which may not fit a 64-bit column.
- **Empty input** prints `type empty`.

## Verify

```bash
python3 scripts/numeric_scale.py --self-test
```

Checks integer, float with scale 2, big-integer, empty and unparseable cases.
