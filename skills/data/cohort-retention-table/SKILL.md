---
name: cohort-retention-table
description: Use when signup/activity events must become a monthly retention table by signup cohort. Groups users by signup month and reports the percentage active in each following month (M0..Mn).
---

# Cohort Retention Table

Overall "active users" hides whether the product retains people. A cohort table splits
users by the month they signed up and shows what fraction of each cohort did anything
in month 0, month 1, month 2, and so on. This builds that table from two dates per
event row using stdlib only.

## When to use

- A signup/activity event export exists (CSV with user_id, signup_date, activity_date)
  and a retention chart is needed for a report or deck.
- Comparing retention across acquisition months or after a release.
- Checking whether retention is improving or just growing with new users.
- Validating an analytics implementation before building dashboards.

Not for: DAU/WAU/stickiness calculations, revenue retention/NRR (needs amounts),
cohorts defined by first-purchase instead of signup (preprocess the event file), or
survival curves with censoring.

## Inputs

- CSV with columns `user_id,signup_date,activity_date` in `YYYY-MM-DD`.
- Multiple rows per user allowed (one per activity day).
- Optional `--months N` for the number of periods after signup to report (default 6).

Rules: cohort month = month of signup; the signup month itself counts as active in M0;
activity before signup is ignored; retention in M*k* = unique cohort users with at
least one activity date in the calendar month k months after signup, divided by cohort
size.

## Steps

1. **Export events** with the user's signup date repeated on each activity row (or the
   first event row per user). A row with signup date and no activity still counts the
   user in the cohort and M0.
2. **Run the table**:

   ```bash
   python3 scripts/cohort_retention.py events.csv --months 3
   ```

3. **Read across rows**: a falling M1..M3 rate is normal; compare M1 across cohorts to
   see product changes. M0 is always 100% by definition here.
4. **Watch cohort sizes**: a cohort of 1–5 users produces 0%/100% swings — group small
   cohorts (e.g. by quarter) or annotate the size column.
5. **Check the last cohort**: it has fewer observed months than requested because the
   future hasn't happened; rates in far-right columns are not comparable to older
   cohorts.
6. **Re-run monthly** with the same file schema to spot trends.

## Expected output

```
cohort   users  M0      M1      M2      M3     
2027-01      3  100.0%  33.3%  33.3%   0.0%
2027-02      1  100.0%   0.0% 100.0%   0.0%
```

## Worked example

`examples/events.csv` has three January signups and one February signup, with a few
activity dates spread into February and March:

```bash
$ python3 scripts/cohort_retention.py examples/events.csv --months 3
cohort   users  M0      M1      M2      M3     
2027-01      3  100.0%  33.3%  33.3%   0.0%
2027-02      1  100.0%   0.0% 100.0%   0.0%
```

For Jan: u1 active in Feb (M1), u3 active in Mar (M2), nobody in Apr (M3). For Feb:
u4's April activity lands in M2. With three users, a single user is 33.3% — note the
small size when presenting.

## Failure cases

- **Cohorts too small**: retention percentages swing wildly with 5–20 users. Aggregate
  months into quarters or show raw counts alongside percentages.
- **Signup month counted as M0**: expected here, but some teams define M0 as the first
  full month after signup; shift dates or adjust interpretation.
- **Incomplete recent cohorts**: the newest cohort has no data for future months (shown
  as 0.0%); do not read it as churn. Only compare columns where all cohorts have had
  time to mature.
- **Timezone edges**: dates are taken literally as `YYYY-MM-DD`; an activity near
  midnight UTC may belong to a different month in local time. Normalize timezone
  before export.
- **Duplicate activity rows**: deduplicated per user-month by the set logic, so extra
  rows in the same month don't inflate retention.
- **Missing columns or bad dates** exit 2 with the line number; fix the export.
- **Revenue/feature retention** is not derivable from activity-only rows; filter
  events to the relevant action before running.

## Verify

```bash
python3 scripts/cohort_retention.py --self-test
```

Asserts January cohort size 3 with retained [3,1,1,0] over M0–M3, February retained
[M0=1, M2=1], the 33.3% M1 rate, and rendered output contains a cohort header.
