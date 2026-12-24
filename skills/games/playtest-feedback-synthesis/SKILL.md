---
name: playtest-feedback-synthesis
description: Use when a playtest produced messy notes from several players and you need decisions, not a pile of opinions. Clusters feedback by which system it touches, separates signal from taste, and outputs a ranked change list with evidence.
---

# Playtest Feedback Synthesis

Five players say "the combat is weird", one says "the sword is too heavy", another says
"stamina is invisible". Three different complaints, one bug. This skill clusters raw
playtest notes by the system underneath them and ranks what to change.

## When to use

- Playtest notes exist as a spreadsheet, chat log, or voice transcript.
- A demo session produced more feedback than hours available to act on.
- Deciding whether "nobody understood the tutorial" is a tutorial problem or a pacing problem.
- After a release, reading reviews for actionable design signals.

Not for: statistical validation (five players prove nothing about your market — state that
limitation in the report), or bug triage from an automated telemetry run.

## Inputs

- Raw notes per player (keep the player id attached; attribution matters for counting).
- The game's system list (movement, combat, progression, UI, economy, onboarding…).
- Optional: session recordings or telemetry (death positions, time-to-first-death, time in
  tutorial) to cross-check what players *said* against what they *did*.
- Player experience level per tester (novice / genre-familiar / expert).

## Steps

1. **Split notes into single observations.** One line each: player, what happened, what they
   said. Split compound sentences — "the tutorial is slow and combat is unclear" is two.
2. **Tag each observation with a system**, then rewrite it as an *observation* rather than a
   *solution*: "player stopped moving 14 s after the first enemy appeared" beats "needs a
   tutorial popup".
3. **Look for the mechanism, not the wording.** Group observations that share a cause:
   "weird combat" + "sword too heavy" + "invisible stamina" → all three are feedback about
   stamina readability in combat. Name the mechanism in the cluster.
4. **Count reach and severity.** Reach = how many distinct players hit it. Severity =
   does it stop play (blocker), distort it (design), or merely annoy (polish). Prefer
   clusters where reach and severity are both high — those are the fixes that earn the slot.
5. **Separate taste from signal.** A single expert saying "swing timing feels cheap" is
   taste unless it recurs across skill levels. Note expert-only clusters separately and do
   not average them with novice confusion.
6. **Cross-check against behaviour** where telemetry exists: if three players *said* the
   tutorial was fine but all three failed the first encounter, the telemetry wins.
7. **Output the ranked list** with, per item: mechanism, reach, severity, evidence (player
   quotes with ids), proposed change, and what to watch in the next test to know it worked.

## Expected output

```
#  cluster                reach  sev      evidence (player ids)
1  stamina unreadable in combat  4/5   design  "hit me out of nowhere" (P2), "sword too heavy" (P4),
                                              telemetry: 3 players dodged 0 times before death
   change: show stamina bar adjacent to the dodge icon; retest: dodge attempts / minute
2  tutorial pacing too slow  3/5   design  "I just wanted to fight" (P1, P3, P5)
   change: allow skip after first 3 steps; retest: time-to-first-combat < 90s
3  enemy telegraph colour  2/5   polish   (P3, P5)
#  taste-only (expert unanimity, no novice signal)
   swing recovery 0.4s "feels cheap" (P1 expert) — monitor, do not change yet
```

## Worked example

Five testers, 43 raw observations → 38 single observations → 11 clusters. Two clusters had
reach ≥3/5 with design severity (stamina readability, tutorial pacing); the rest were polish
or single-player taste. Of the 43 raw lines, 9 were actually one bug ("combat weird" was the
same stamina problem in different words), which is exactly why the clustering step exists.

## Failure cases

- **Players propose solutions that miss their own problem.** "Add a minimap" often means
  "I got lost once". Always rewrite to the observed behaviour before clustering.
- **Small n**: with 5 testers, "3/5" is not a percentage of your players. Report it as
  counts and say the cohort is small; never publish "60% of players want X" from a playtest.
- **Leading questions in the session** ("did you like the stamina system?") produce
  agreement, not data. Flag those notes as contaminated and weight them lower.
- **Novice noise vs expert taste**: mixing the two averages them into a useless middle.
  Keep cohorts separate until the ranking step.
- **Silence is data too**: if nobody mentioned the audio, either it is fine or nobody
  noticed it exists — check telemetry for mute toggles and volume changes before concluding.

## Verify

- Every raw observation appears in exactly one cluster (count in = count out, minus
  duplicates you merged on purpose and said so).
- Each of the top three items names a mechanism, not a feature request, and cites player ids.
- Telemetry claims are quoted with the number they came from.
- The report states the sample size and its limitation in one sentence.
