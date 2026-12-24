---
name: attendance-threshold-check
description: Use when a student attendance log needs percentages flagged against a minimum target.
---

# Attendance Threshold Check

Computes per-student attendance percentage from a long-format log
(`student,date,status`) and flags anyone below a minimum such as a course's 75%
requirement. Excused absences are excluded from the denominator unless
`--count-excused` is passed.

## When to use

- Semester progress check: which students are below a 75% or 80% attendance
  policy.
- Generating the list of at-risk students for advising.
- Auditing a school's attendance export before a compliance report.
- Checking whether excused absences push a student under the line (run both ways).

Not for: weighted attendance (partial sessions), tardiness weighting, or
time-zone conversions — dates are not parsed, only counted.

## Inputs

- CSV with columns `student,date,status`.
- Status values: `present`/`p`/`yes`/`y`/`late`/`l`/`1`/`true` count as present;
  `absent`/`a`/`no`/`n`/`0`/`false` as absent; `excused`/`e` excluded by default;
  any other value is counted as `unknown` and left out of the percentage.
- `--min` threshold percent (default 75).
- `--count-excused` include excused sessions in the denominator.
- Optional `--json`.

## Steps

1. Export the log in long format, one row per student per session.
2. Run with default (excused excluded) — this usually matches steady-state
   attendance policy.
3. Read `sessions`, `present`, `absent`, `excused`, and `pct`; rows with
   `BELOW` need follow-up.
4. If your policy counts excused absences against a student (some do), run with
   `--count-excused` and compare.
5. Check `unrecognised statuses` — any unknown codes indicate a bad export and
   are excluded from percentages.

## Expected output

Table with columns student/sessions/present/absent/excused/pct, `BELOW` marker
on flagged students, `below minimum N` summary, and a note when unrecognised
statuses exist. Exit code 1 if anyone is below the threshold.

## Worked example

```bash
$ python3 scripts/attendance_check.py examples/attendance.csv
Attendance check: examples/attendance.csv (min 75%, excused excluded)
student              sessions present absent excused    pct
Ada                         5       3      1       1   75.0
Bob                         4       3      1       0   75.0
Cy                          3       1      2       0   33.3  BELOW
below minimum 1
```

Ada has 4 counted sessions (3 present, 1 absent; the excused one excluded), so
75.0 sits exactly on the line and is not flagged; Cy is at one third and is
flagged. Note the tool treats the threshold as a floor (`<` not `<=`).

## Failure cases

- **Different column names**: the script reads `student`, `date`, `status` by
  exact name; rename headers before running.
- **Blank student** rows are skipped; blank statuses count as `unknown`.
- **Threshold boundary**: exactly 75% with `--min 75` is not "below"; use
  `--min 75.1` if your policy is strict-greater-than.
- **Repeated dates** for the same student are counted twice — deduplicate the
  export first.
- **Many unknown statuses** mean the percentage is computed on fewer rows than
  expected; check the `unknown` column in `--json`.
- **No students** in file prints an empty table and exits 0.

## Verify

```bash
python3 scripts/attendance_check.py --self-test
```

The self-test asserts Ada = 50.0% (excused excluded) and 33.3% (excused counted),
Bob = 100.0% with one unrecognised status, Cy = 0.0%, sessions totals, and
`unknown_statuses` = 1.
