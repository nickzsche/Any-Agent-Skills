---
name: ics-recurrence-audit
description: Use when an .ics calendar file or invitation shows events at the wrong time, on the wrong days, one day short, or twice, when a cancelled or moved occurrence still appears, or before you publish a generated calendar feed.
---

# ICS Recurrence Audit

Lists the occurrences an iCalendar file really produces and reports recurrence and time zone errors. A
calendar with these errors imports without a message. The traps:

- **`UNTIL` is in UTC and exact to the second.** `UNTIL=20261222T000000Z` ends the series before the
  meeting on 22 December, not after it.
- **`EXDATE` must be the start moment of the occurrence.** `EXDATE;VALUE=DATE:20261201` on an event with
  a time removes nothing.
- **`DTEND` of an all-day event is the day after the last day.** "27 to 30 December" ends with `20261231`.
- **`BYMONTHDAY=31` skips short months.** Nothing moves to the 30th. The last day is `BYMONTHDAY=-1`.
- **`COUNT` includes `DTSTART` and the occurrences that `EXDATE` removes.**
- **A `VTIMEZONE` is a copy of the rules from the day of the export.** Turkey stopped changing clocks in
  2016, but many files still contain the old rule. Clients that use the file and clients that use the
  zone name then disagree by an hour.
- **A series that starts in UTC (`Z`) moves by an hour on the wall clock** when daylight saving changes.

## When to use

- "The meeting is an hour off for some people", "the last one is missing", "I deleted it but it is still
  there".
- Review of code that writes `.ics` files, with its output as the test file.
- "Which dates does this RRULE give?"

Not for: finding a time that suits several zones (`timezone-meeting-window`), free/busy search, or
CalDAV server problems. Tasks and journals (`VTODO`, `VJOURNAL`) are not read.

## Inputs

- One `.ics` file. For a feed, save it first: `curl -sS -o feed.ics URL`. Private feed URLs contain a
  token, so do not put them into a report.
- `--from`, `--to`: the window, default 365 days from the earliest event. For an old feed set `--from`.
- `--tz ZONE`: show everything as a person in that zone sees it.
- `--json` for tests in CI.

## Steps

1. Get the raw file, not a file exported again from the client that shows the problem. A client repairs or
   loses data on import.
2. List the occurrences and compare them with the dates the user expects:

   ```bash
   python3 scripts/ics_audit.py --from 2026-11-01 --to 2026-12-31 examples/club.ics
   ```

3. Correct the errors in the program that writes the file, not only in the file:

   | Rule | Fix |
   |---|---|
   | `until-cuts-last-day` | Take the end of the last day in the event's zone and convert it to UTC |
   | `until-type` | UTC with `Z` if DTSTART has a zone, no `Z` if it is floating, a plain date if it is a date |
   | `exdate-type`, `exdate-no-match` | Same form, same `TZID` and same time as DTSTART |
   | `orphan-override` | `RECURRENCE-ID` is the **original** start, not the new one |
   | `duplicate-uid` | One UID per series; a changed occurrence has the same UID plus `RECURRENCE-ID` |
   | `vtimezone-differs` | Update the time zone data of the writing program |
   | `no-vtimezone`, `unknown-tzid` | Use an IANA name and add its `VTIMEZONE` |
   | `utc-recurrence`, `floating-time` | Write `DTSTART;TZID=...` with local time |
   | `skipped-months` | Ask what is meant; `BYMONTHDAY=-1` if it is the last day |
   | `all-day-end`, `timed-all-day` | `VALUE=DATE` and DTEND = last day + 1 |

4. For events people already have, raise `SEQUENCE` and keep the `UID`. With a new UID they get the event
   twice.
5. Run the script again on the new file, once with `--tz` for each zone that has participants.

## Expected output

One line per occurrence with date, weekday, time, UTC offset and title, `[changed]` for a moved one and
`[cancelled]` for `STATUS:CANCELLED`. Then findings as `FILE:LINE [severity] rule: message`. Exit code 1 if
there is an error, 0 if not, 2 if the file cannot be read.

## Worked example

`examples/club.ics` is a made-up export from the calendar of a rowing club:

```bash
$ python3 scripts/ics_audit.py examples/club.ics
2026-10-02 to 2027-10-02, times in the zone of each event
  2026-10-02 Fri 10:00-10:30 +02:00  Sponsor call
  2026-10-31 Sat all day  Collect fees
  2026-11-06 Fri 09:00-09:30 +01:00  Sponsor call
  2026-11-17 Tue 18:30-20:00 +01:00  Training
  2026-11-25 Wed 18:30-20:00 +01:00  Training (moved to Wednesday) [changed]
  2026-12-01 Tue 18:30-20:00 +01:00  Training
  2026-12-04 Fri 09:00-09:30 +01:00  Sponsor call
  2026-12-08 Tue 18:30-20:00 +01:00  Training
  2026-12-10 Thu 20:00-21:00 +02:00  Video call with the Istanbul club
  2026-12-15 Tue 18:30-20:00 +01:00  Training
  2026-12-27 Sun all day to 2026-12-29 Tue (3 days)  Winter camp, 27 to 30 December
  2026-12-31 Thu all day  Collect fees
  2027-01-31 Sun all day  Collect fees
examples/club.ics:20 [error] vtimezone-differs: Europe/Istanbul: on 2026-12-10 the VTIMEZONE says +02:00, the current IANA data says +03:00; clients that know the name show another time than those that use the file
examples/club.ics:41 [warning] until-cuts-last-day: Training: UNTIL=20261222T000000Z is the first second of that day in UTC, so the occurrence at 2026-12-22 18:30 is dropped
examples/club.ics:42 [error] exdate-type: Training: EXDATE 20261201 must be the start time like DTSTART; it removes nothing
examples/club.ics:56 [warning] utc-recurrence: Sponsor call: repeats at a fixed UTC time, so the time in Europe/Berlin changes with daylight saving; use DTSTART;TZID=Europe/Berlin
examples/club.ics:65 [warning] skipped-months: Collect fees: months without day 31 have no occurrence, nothing moves to the last day; BYMONTHDAY=-1 is the last day
6 events, 13 occurrences, 2 errors, 3 warnings
```

How to read it:

- **22 December is missing.** The club wanted training up to and including that day.
- **1 December is listed,** although it was cancelled: the `EXDATE` has no time.
- **The winter camp has 3 days, the title says 27 to 30.** No rule can find that; compare the listed days
  with the text. DTEND must be `20261231`.
- **"Collect fees" skips November.**
- **The call with Istanbul** is at 20:00 local time, but the file says that is 18:00 UTC. It is 17:00 UTC.

With the `UNTIL` and the `EXDATE` corrected (23:59:59 in Berlin is 22:59:59 UTC in winter):

```bash
$ sed 's/UNTIL=20261222T000000Z/UNTIL=20261222T225959Z/; s/EXDATE;VALUE=DATE:20261201/EXDATE;TZID=Europe\/Berlin:20261201T183000/' examples/club.ics > /tmp/club-fixed.ics
$ python3 scripts/ics_audit.py --from 2026-11-17 --to 2026-12-23 /tmp/club-fixed.ics
2026-11-17 to 2026-12-23, times in the zone of each event
  2026-11-17 Tue 18:30-20:00 +01:00  Training
  2026-11-25 Wed 18:30-20:00 +01:00  Training (moved to Wednesday) [changed]
  2026-12-04 Fri 09:00-09:30 +01:00  Sponsor call
  2026-12-08 Tue 18:30-20:00 +01:00  Training
  2026-12-10 Thu 20:00-21:00 +02:00  Video call with the Istanbul club
  2026-12-15 Tue 18:30-20:00 +01:00  Training
  2026-12-22 Tue 18:30-20:00 +01:00  Training
/tmp/club-fixed.ics:20 [error] vtimezone-differs: Europe/Istanbul: on 2026-12-10 the VTIMEZONE says +02:00, the current IANA data says +03:00; clients that know the name show another time than those that use the file
/tmp/club-fixed.ics:65 [warning] skipped-months: Collect fees: months without day 31 have no occurrence, nothing moves to the last day; BYMONTHDAY=-1 is the last day
6 events, 7 occurrences, 1 errors, 1 warnings
```

## Failure cases

- **`error: feed.ics: no VCALENDAR in the file`.** Usually a login page or an error page. Look at the first
  lines with `head`.
- **`not-expanded`.** `BYWEEKNO`, `BYYEARDAY`, `BYHOUR`, hourly rules and `RANGE=THISANDFUTURE` are not
  supported. Only the first occurrence is listed, or only one is changed. Expand these with the package
  `recurring-ical-events`.
- **`unknown-tzid` for names such as `W. Europe Standard Time`.** Windows names are fine only with a
  `VTIMEZONE` in the file. Here they are read as UTC, so the listed times are wrong until it is fixed.
- **The list is right, but the client shows something else.** The client has an old copy. Subscribed feeds
  are read again only every few hours. Import the file into an empty test calendar.
- **`vtimezone-differs` for events long ago.** Many programs write only the rules of the current year.
  Set `--from` to today; without a finding then it does not matter.
- **`start-not-in-rule`.** The first event is on a Monday, the rule says Tuesday. Clients show the Monday or
  leave it out. Move DTSTART to the first Tuesday.
- **No zone data on Windows.** Python has none there: `pip install tzdata`.

## Verify

```bash
$ python3 scripts/ics_audit.py --self-test
self-test ok
```

The self-test uses the examples printed in RFC 5545, section 3.8.5.3. The rule expansion was also compared with
`python-dateutil` on 6,334 random rules without a difference. (Weekly rules with `BYSETPOS` were left out,
because `dateutil` does not count from the start of the first week.) On the 106 calendars in the tests of
`recurring-ical-events`, 87 give the same start times. The others are broken files or use the features listed
as not supported.

After a fix, the list must contain the dates the user named, the script must report `0 errors`, and a test
calendar in the client that had the problem must show the same list.
