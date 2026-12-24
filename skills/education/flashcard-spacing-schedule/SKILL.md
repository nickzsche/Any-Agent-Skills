---
name: flashcard-spacing-schedule
description: Use when you need the spaced-repetition intervals for a flashcard from its recall quality scores, or want to see how the SM-2 algorithm's ease factor and intervals evolve before implementing or tuning it.
---

# Flashcard Spacing Schedule

SM-2 is the algorithm behind most spaced-repetition apps: after each recall the interval
grows by the card's ease factor, and a failed recall resets it. This replays a sequence
of quality scores (0–5) and prints the interval, ease and calendar day of every review
so you can see what a study plan actually looks like.

## When to use

- Building or checking a flashcard app's scheduling code against a reference.
- Explaining to a learner why a card came back after one day or in six weeks.
- Testing how a lapse (quality below 3) changes the long-term interval.
- Choosing a starting ease for a new deck.

Not for: Anki's newer FSRS algorithm (different model), or a whole deck's daily workload
(this is one card's timeline).

## Inputs

- `--reviews`: comma-separated quality scores, oldest first. 5 perfect recall,
  4 with hesitation, 3 with effort, 2 or below a lapse.
- `--ease`: starting ease factor, default 2.5.

## Steps

1. **Collect the scores** for one card from the app's review log, or write the sequence
   you want to test.
2. **Run**:

   ```bash
   python3 scripts/flashcard_schedule.py --reviews 5,4,3,5,2,4
   ```

3. **Read the table**: interval is the gap after that review, "falls on day" counts from
   the first review. The final line gives the next interval.
4. **Check a lapse**: find the row where quality dropped below 3; the interval resets to
   1 and the ease falls by 0.2 or more.
5. **Tune the starting ease** only after seeing a few real sequences; 2.5 is a sane default.

## Expected output

```
Review  Quality  Interval (days)  Ease   Falls on day
      1        5                1  2.60              0
      2        4                6  2.60              1
      3        3               16  2.46              7
      4        5               39  2.56             23
      5        2                1  2.24             62
      6        4                1  2.24             63
Next review in 1 day(s); ease 2.24.
```

Exit status: 0 on success, 2 on invalid input (empty list, score outside 0–5,
non-positive ease).

## Worked example

A card reviewed six times with scores 5, 4, 3, 5, 2, 4:

```bash
$ python3 scripts/flashcard_schedule.py --reviews 5,4,3,5,2,4
Review  Quality  Interval (days)  Ease   Falls on day
      1        5                1  2.60              0
      2        4                6  2.60              1
      3        3               16  2.46              7
      4        5               39  2.56             23
      5        2                1  2.24             62
      6        4                1  2.24             63
Next review in 1 day(s); ease 2.24.
```

Intervals 1 → 6 → 16 → 39 days until the lapse on day 62, which resets the card to 1 day
and costs about 0.3 ease. With all 5s the same six reviews would reach 1 → 6 → 16 → 40
→ 100 days; run `--reviews 5,5,5,5,5,5` to compare.

## Failure cases

- **Scores out of range**: 6 or −1 is rejected with exit 2.
- **Empty `--reviews`**: rejected; a schedule needs at least one review.
- **Treating quality 3 as a pass**: it is, in SM-2, but it still lowers ease; a run of 3s
  shortens intervals. Push for 4 or 5 by making cards simpler.
- **First interval**: SM-2's first successful interval is 1 day and the second is 6,
  regardless of ease; the ease only affects the third interval onward.
- **Ease floor**: the algorithm clamps at 1.3, so a long run of lapses cannot push a
  card below that.

## Verify

```bash
python3 scripts/flashcard_schedule.py --self-test
```

Asserts the worked example's intervals 1, 6, 16, 39, 1, 1 and days 0, 1, 7, 23, 62, 63,
ease values 2.60, 2.46 and 2.24 at the expected rows, that 40 consecutive 3s never drop
ease below 1.3, and that 6, an empty list and −1 raise.
