---
name: timezone-meeting-window
description: Use when people in several time zones need a recurring meeting and you want the start times that fall inside everyone's business hours, or the least-bad compromise when no slot fits.
---

# Timezone Meeting Window

"Let's meet at 10" means three different hours across three continents. This takes a
list of IANA time zones, a business-hour window and a meeting length, and prints the
slots that fit everyone, or the compromise that leaves the fewest people outside
their hours.

## When to use

- Scheduling a standup, review or interview across two or more time zones.
- Picking a recurring slot that survives daylight-saving changes (check a January
  and a July date).
- Deciding whether a weekly sync is viable at all or should become asynchronous.

Not for: finding free/busy from calendars (this knows time zones, not availability),
or "what time is it in X right now" (use a clock).

## Inputs

- `--zones`: comma-separated IANA names, e.g. `Europe/Istanbul,America/New_York`.
- `--early`, `--late`: business hours in each zone's local time, default 9 and 18.
- `--length`: meeting length in hours, default 1.
- `--day`: date to evaluate, `YYYY-MM-DD`, default 2026-06-15. DST means the answer can
  differ between winter and summer; check both.

## Steps

1. **Collect the zones** as IANA names, not abbreviations: `CET` is ambiguous,
   `Europe/Berlin` is not.
2. **Decide the hours** people will actually accept; 9–18 is a default, not a rule.
3. **Run**:

   ```bash
   python3 scripts/meeting_window.py --zones Europe/Istanbul,America/New_York --day 2026-06-15
   ```

4. **Pick a slot** from the listed range; prefer one that is not at the edge for the
   zone with the smallest overlap.
5. **Re-run with a winter date** (`--day 2026-01-15`) if the meeting recurs; a slot that
   only works in summer will break in November.

## Expected output

```
3 slot(s) fit everyone's business hours:
  Earliest Europe/Istanbul 16:00 | America/New_York 09:00
  Latest   Europe/Istanbul 17:00 | America/New_York 10:00
```

Exit status: 0 when at least one slot fits everyone, 1 when only a compromise exists,
2 on invalid input (unknown zone, `--early` not before `--late`, length outside the window).

## Worked example

A one-hour meeting between Istanbul and New York on 15 June 2026:

```bash
$ python3 scripts/meeting_window.py --zones Europe/Istanbul,America/New_York --day 2026-06-15
3 slot(s) fit everyone's business hours:
  Earliest Europe/Istanbul 16:00 | America/New_York 09:00
  Latest   Europe/Istanbul 17:00 | America/New_York 10:00
```

Istanbul is 7 hours ahead of New York in summer, so the overlap is 16:00–18:00 Istanbul,
09:00–11:00 New York. Adding Tokyo (`--zones Europe/Istanbul,America/New_York,Asia/Tokyo`)
gives no full overlap; the script reports the best compromise and names the zone left
outside its hours. (Tokyo and Los Angeles do share one slot — Tokyo 09:00 is Los Angeles
17:00 — so "no overlap" needs a 12-hour gap such as Tokyo and São Paulo.)

## Failure cases

- **Abbreviations**: `EST`, `CST`, `IST` are rejected or ambiguous; use IANA names.
- **DST drift**: a 16:00 slot in June is 15:00 in New York in January; recurring meetings
  need both dates checked.
- **Half-hour zones**: `Asia/Kolkata` (UTC+5:30) and `Asia/Kathmandu` (+5:45) shift the
  grid by 30 or 45 minutes; slots are still on the half hour in the first zone.
- **Window equal to length**: one slot only; widening `--late` by an hour gives more
  room.
- **Everyone outside hours**: exit 1 with a compromise; rotate the inconvenience or
  record the meeting.

## Verify

```bash
python3 scripts/meeting_window.py --self-test
```

Asserts a full 17-slot overlap for two same-offset zones, 16:00 Istanbul / 09:00 New
York as the earliest of three slots on 15 June 2026, no full overlap between Tokyo and
São Paulo, and that an unknown zone, an empty list, an inverted window and a zero
length each raise.
