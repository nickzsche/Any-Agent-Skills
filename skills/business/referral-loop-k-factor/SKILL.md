---
name: referral-loop-k-factor
description: Use when estimating how a referral program's invites per user and conversion drive growth.
---

# Referral Loop K-factor

Computes the K-factor (invites × conversion) of a referral loop, the implied
organic growth multiplier per cycle, and how many cycles it takes to multiply
the user base by 10. It is a cohort model — it assumes every new user behaves
like the average, which is optimistic at scale.

## When to use

- Deciding whether a referral program can grow the product on its own.
- Comparing "more invites" vs "higher conversion" as the lever to fund.
- Sanity-checking a growth projection that assumes viral growth.

Not for: paid acquisition ROI, churn modelling, or network-effect products
where value grows with user count.

## Inputs

- `--invites` average invites sent per user.
- `--conversion` fraction of invites that become users (0–1).
- Optional `--cycles` for a per-cycle user table, `--json`.

## Steps

1. Measure invites per user and invite→signup conversion from the product
   analytics (both over the same cohort).
2. Run the script.
3. K ≥ 1 means every user replaces itself — self-sustaining growth. K < 1
   means the loop decays and paid/SEO must fill the gap.
4. Read `multiplier` (1 + K): the factor the user base grows by per cycle if
   every user passes through the loop once.
5. Pick the lever with the most headroom: invites typically have more
   headroom than conversion, but conversion is cheaper to move.

## Expected output

K-factor, per-cycle multiplier, users after N cycles from one seed user, and
cycles to 10× (or "never" when K < 1).

## Worked example

```bash
$ python3 scripts/k_factor.py --invites 3 --conversion 0.2 --cycles 3
K-factor         0.60
cycle multiplier 1.60x
users after cycle 1: 1.60
users after cycle 2: 2.56
users after cycle 3: 4.10
cycles to 10x     4.9
```

Three invites at 20 % conversion gives K = 0.6 — below 1, so the loop alone
cannot sustain growth, but it still multiplies every cohort by 1.6×. Doubling
conversion to 0.4 reaches K = 1.2 and the loop becomes self-sustaining.

## Failure cases

- **Conversion above 1** raises `ValueError` — more signups than invites is a
  tracking bug, not a viral loop.
- **Invites inflated by a one-time prompt** (e.g. pre-checked "invite all
  contacts") measure a spike, not a habit; use a steady-state cohort.
- **K < 1 reported as failure** — it still contributes growth; the loop just
  needs another channel beside it.
- **Negative invites** raise `ValueError`.

## Verify

```bash
python3 scripts/k_factor.py --self-test
```

Checks K = 0.6 / multiplier 1.6 for the worked example, that K = 1 never
reaches 10× on its own, and rejection of conversion > 1.
