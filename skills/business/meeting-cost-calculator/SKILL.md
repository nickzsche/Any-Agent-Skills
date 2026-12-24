---
name: meeting-cost-calculator
description: Use when estimating the cost of a meeting or a recurring meeting series from hourly rates.
---

# Meeting Cost Calculator

Turns a meeting (attendee hourly rates × duration) into a per-meeting cost and
scales it to a recurring series (weekly, monthly, daily). It exists to make the
cost of recurring syncs concrete, not to budget fully-loaded employer cost —
rates are whatever you pass in.

## When to use

- A standing meeting is up for review and someone asks "what does this cost?".
- Comparing two recurring exam/design/review slots.
- Making the case to shorten or cut a 30-minute weekly sync.
- Estimating the cost of a one-off workshop with outside consultants.

Not for: contractor invoicing, fully loaded cost (add benefits/overhead to the
rate before passing it), calendar scheduling, or tracking actual time spent.

## Inputs

- `--attendees "name:rate,name:rate,..."` (hourly rate in any currency,
  optional names), or `--people N --rate R` for a uniform group.
- `--minutes` meeting length (default 30).
- `--recurrence` meetings per year (default 52 for weekly; use 12 monthly,
  250 daily, 1 for a one-off).
- `--currency` symbol (default `$`).

## Steps

1. Collect hourly rates: for salaried people, `annual_salary / 2000` is a
   rough hourly figure; or use an hourly contractor rate directly.
2. Run with `--attendees` for a mixed group, `--people`/`--rate` otherwise.
3. Read `per meeting` and `per year`; the per-person lines show who dominates.
4. Compare against the meeting's output before deciding to cut it: a 30-minute
   3-person sync at $135 each week is $7,020 a year.
5. Pass `--recurrence 1` for a one-off session.

## Expected output

Per-person lines `name  $rate/h -> $cost`, then `per meeting` total and
`per year (N)` total, currency-symbol prefixed, thousands separated.

## Worked example

```bash
$ python3 scripts/meeting_cost.py --attendees "alice:120,bob:90,carol:60" --minutes 30
meeting          3 people x 30 min
  alice        $120/h -> $60.00
  bob          $90/h -> $45.00
  carol        $60/h -> $30.00
per meeting      $135.00
per year (52)    $7,020.00
```

The same meeting at 45 minutes costs $202.50 a week, $10,530 a year — the
per-person lines make the cost of a longer slot obvious.

## Failure cases

- **Missing rate**: `alice` without `:rate` errors `attendee must be
  name:hourly_rate`; `--people` without `--rate` errors too.
- **Wrong recurrence**: the default is 52; a monthly meeting at the default
  overstates the annual cost by 4.3×. Pass `--recurrence 12`.
- **Not fully loaded cost**: rates as passed; add benefits, office, and tools
  (often 1.3–1.5× salary/2000) if you mean total cost of employment.
- **Salaried precision**: `salary / 2000` assumes 40 h × 50 weeks; part-time
  staff or different working weeks need their own divisor.
- **Currency mismatch**: rates in different currencies cannot be mixed; the
  script just sums them. Convert first.
- **Fractional minutes** work (e.g. 12.5) since the calculation is per minute.

## Verify

```bash
python3 scripts/meeting_cost.py --self-test
```

Asserts the $105 per-meeting and $5,460 per-year result for a 30-minute
alice/bob meeting, a uniform `--people 6 --rate 80` case, and ValueError on a
missing rate and on `--people` without `--rate`.
