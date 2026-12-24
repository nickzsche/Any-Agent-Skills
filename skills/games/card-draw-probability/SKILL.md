---
name: card-draw-probability
description: Use when you need the exact probability of drawing at least one copy of a card within an opening hand or N draws, without replacement, for deck building or rules questions.
---

# Card Draw Probability

Computes the exact hypergeometric probability of seeing at least one copy of a target card in
N draws from a deck, plus the full distribution for small draw counts. Answers questions like
"four copies in a 60-card deck: how often do I have one by turn three?" with a number instead
of a guess.

## When to use

- Deciding how many copies of a key card a deck needs.
- Checking whether a mulligan rule is worth using.
- Settling a rules dispute about odds at the table.

Not for: drawing with replacement (dice, coin flips), multi-card combos requiring two different
cards at once, or sequential decisions (use a simulator).

## Inputs

- `--deck`: total cards in the deck.
- `--targets`: copies of the target card in the deck.
- `--draws`: cards drawn without replacement.

## Steps

1. **Count** the deck size, the copies of the target and the number of draws (opening hand plus
   turns of draw).
2. **Run**:

   ```bash
   python3 scripts/card_draw_probability.py --deck 60 --targets 4 --draws 10
   ```

3. **Read** the at-least-one probability; the per-k line shows how often you see exactly 1, 2, ... copies.

## Expected output

```
P(at least one of 4 targets in 10 draws from 60): 0.5277 (52.8%)
P(exactly k): k=0:0.472  k=1:0.402  k=2:0.113  k=3:0.012  k=4:0.000
```

Exit status: 0 on success, 2 on bad input.

## Worked example

A 60-card deck with 4 copies, 10 draws (opening 7 plus three turns):

```bash
$ python3 scripts/card_draw_probability.py --deck 60 --targets 4 --draws 10
P(at least one of 4 targets in 10 draws from 60): 0.5277 (52.8%)
P(exactly k): k=0:0.472  k=1:0.402  k=2:0.113  k=3:0.012  k=4:0.000
$ echo $?
0
```

Just over half the time. With 15 targets in 60 cards (a land-style count) and 10 draws the
probability is 95.8%.

## Failure cases

- **Targets above the deck**: `--targets 61 --deck 60` → exit 2.
- **Guaranteed draws**: 4 targets in a 10-card deck with 7 draws always includes one; the
  formula returns exactly 1.0.
- **Zero targets or zero draws**: probability 0.0, not an error.
- **Per-k line is omitted** when draws or targets exceed 12 to keep the output readable.

## Verify

```bash
python3 scripts/card_draw_probability.py --self-test
```

Asserts the 4-in-52 value (cross-checked against a Monte Carlo run), the exactly-k value, the
guaranteed case, and that the k distribution sums to 1.
