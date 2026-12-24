---
name: timestamp-offset-audit
description: Use when auditing CSV timestamp columns for missing timezones or mixed UTC offsets before loading them into a database or joining across systems.
---

# Timestamp Offset Audit

A column of ISO timestamps looks fine until half the rows are naive and the rest
carry different offsets. Comparing them without normalization silently shifts events
by hours. This scans every timestamp-like column in a CSV and reports naive values,
distinct offsets, the time range and whether the column is safe to parse as one type.

## When to use

- Before importing CSV exports (logs, events, orders, invoices) into a warehouse.
- Investigating a join or sort where timestamps seem hours apart.
- Reviewing an API export after a producer changed its timezone settings.
- Checking that a DST switch produced `+02:00`/`+03:00` rows you expect to see.
- Auditing sample data before writing a schema or parser.

Not for: parsing non-ISO formats (epoch seconds, `DD/MM/YYYY HH:mm`), validating
calendar correctness, or fixing the data — it only reports per column.

## Inputs

- A CSV file with a header row (UTF-8, optional BOM).
- Optional `--columns a,b` to restrict the audit; otherwise every column is checked.
- Optional `--min-parsed N` to ignore sparse columns (default 1).

## Steps

1. **Run the audit** on the file:

   ```bash
   python3 scripts/timestamp_offset_audit.py events.csv
   ```

   Add `--columns created_at,updated_at` when the CSV has many columns.

2. **Read each column line**:
   - `naive=N` — values with no offset. Parsers will assume local time or UTC
     depending on the library, which is the classic source of drift.
   - `offsets=+00:00(1),+03:00(3)` — more than one offset means `mixed offsets`.
   - `range=...` — earliest and latest value in the column.

3. **Decide the fix per column**:
   - Naive values with a known producer timezone: normalize to UTC at ingestion,
     and document the assumed zone in the pipeline.
   - Mixed offsets: these are valid instants, not errors, but the target column must
     be `timestamptz`/`datetime64[ns, UTC]`; sort/compare only after converting to UTC.
   - Single naive + single offset mix: usually one producer writing local time and
     another UTC — fix the producer or the transform, not the report.
4. **Re-run** after the transform; the clean result is `0 with problems` and exit 0.

## Expected output

```
ts: parsed=4 naive=0 offsets=+00:00(1),+03:00(3) range=2026-03-01T09:15:00+03:00..2026-03-02T08:00:00+03:00 -> mixed offsets
updated_at: parsed=4 naive=4 offsets=naive(4) range=2026-03-01T09:15:00..2026-03-02T08:00:00 -> naive timestamps
2 timestamp column(s) checked, 2 with problems
```

Exit status: 0 when every checked column is clean, 1 when any column has problems,
2 on unreadable files or unknown `--columns`.

## Worked example

`examples/events.csv` has `ts` mixing `+03:00` and `+00:00` (the same event written by
two services) and `updated_at` with no offsets at all:

```bash
$ python3 scripts/timestamp_offset_audit.py examples/events.csv
ts: parsed=4 naive=0 offsets=+00:00(1),+03:00(3) range=2026-03-01T09:15:00+03:00..2026-03-02T08:00:00+03:00 -> mixed offsets
updated_at: parsed=4 naive=4 offsets=naive(4) range=2026-03-01T09:15:00..2026-03-02T08:00:00 -> naive timestamps
2 timestamp column(s) checked, 2 with problems
```

`ts` contains one half-hour-shifted instant (`07:40+00:00` = `10:40+03:00`), so the
column is valid as UTC instants but needs normalization. `updated_at` has four naive
values — decide which timezone they came from before loading.

## Failure cases

- **Non-ISO formats** (`01/03/2026 09:00`) are skipped as unparseable unless the column
  still has enough ISO values to pass `--min-parsed`; the tool never guesses formats.
- **`Z` suffix** is normalized to `+00:00`, counted as an offset, not as naive.
- **Free-text columns** with one accidental date can still be reported when
  `--min-parsed` is low — raise it or use `--columns`.
- **Date-only values** parse as midnight naive; they are still flagged as naive.
- **Empty strings** are ignored, not counted as naive.
- **Offset-only differences inside one instant** (`+03:00` vs `+00:00`) are reported
  as mixed offsets even when both are correct — the flag means "needs normalization",
  not "wrong data".

## Verify

```bash
python3 scripts/timestamp_offset_audit.py --self-test
```

Asserts parsing of `+03:00`, `+00:00`, `Z` and naive values, detection of mixed offsets,
naive flagging, `--min-parsed` filtering, exit-code behavior in rendering, and that an
unknown column raises.
