---
name: loot-table-odds
description: Use when a game's loot table needs real drop rates, expected pulls to a target chance, or expected value per pull. Converts item weights into probabilities, 1-in-N odds, pull counts for 50/90/99% and EV from optional value column.
---

# Loot Table Odds

"Weighted random" tables hide how brutal a 1% drop is: 50% of players still haven't
seen it after 69 pulls, and 90% need 229. This turns a CSV of weights into
probabilities, 1-in-N odds, expected pulls for 50/90/99% confidence, drops per 100
pulls, and expected value if item values are given.

## When to use

- Designing or reviewing a game loot table / gacha / drop table.
- Answering "how many runs to farm this?" with actual probabilities.
- Comparing drop rates against player expectations or a monetization offer.
- Checking expected value per pull against a price or currency cost.
- Balancing event boxes, crafting ingredients, card pack odds.

Not for: pity timers / guaranteed-drop systems, without-replacement draws (card
decks), correlated rolls (multiple items per run), or dynamic rates.

## Inputs

- CSV with columns `item,weight[,value]` — weight > 0, value optional (e.g. sell price
  or gold value of the item).
- Optional `--pulls N` to scale the per-100 column (default 1).
- Assumes independent draws with replacement and a single item per roll.

## Steps

1. **List every possible outcome** with its weight exactly as in code/config. Do not
   omit "nothing" — it is a real outcome and affects the denominator.
2. **Add item values** in the third column if you care about expected value per pull
   (e.g. vendor price, or shard equivalent).
3. **Run the tool**:

   ```bash
   python3 scripts/loot_table.py table.csv
   ```

4. **Read the columns**:
   - `prob`: weight / total weight.
   - `1-in`: expected average pulls per drop (1/prob; not the median).
   - `per 100`: expected drops per 100 pulls.
   - `~pulls(50/90/99)`: number of tries for a cumulative chance of at least one drop.
   - `EV`: probability × value; the last line is expected value per roll.
5. **Compare to player time**: e.g. 5% rare → ~14 pulls for 50%, ~45 for 90%, ~90 for
   99%. If a pull costs real money, multiply pulls by cost before publishing odds.
6. **Re-balance weights** and re-run; keep the table and output in the design doc.

## Expected output

```
total weight 100
item                prob     1-in     per 100   ~pulls(50/90/99)   EV
common              70.00%     1.43    70.00   1/2/4         3.500
uncommon            25.00%     4.00    25.00   3/9/17         6.250
rare                 5.00%    20.00     5.00   14/45/90         10.000
expected value per pull: 19.750
```

## Worked example

`examples/table.csv` has common (weight 70, value 5), uncommon (25, 25), rare (5, 200):

```bash
$ python3 scripts/loot_table.py examples/table.csv
total weight 100
item                prob     1-in     per 100   ~pulls(50/90/99)   EV
common              70.00%     1.43    70.00   1/2/4         3.500
uncommon            25.00%     4.00    25.00   3/9/17         6.250
rare                 5.00%    20.00     5.00   14/45/90         10.000
expected value per pull: 19.750
```

A 5% rare needs ~14 pulls for a 50% chance and ~90 for 99%; expected value per pull
is 19.75 (0.7×5 + 0.25×25 + 0.05×200). If a pull costs 10, the EV is nearly 2× cost —
adjust weights or value.

## Failure cases

- **Pity/guarantee systems break the formula**: with a guaranteed drop every N pulls,
  the cumulative chance is higher than independent draws imply. Model the pity state
  separately or note the odds are the "before pity" rate.
- **Multiple drops per run / without replacement**: this assumes one independent roll.
  Card packs without replacement use hypergeometric probabilities, not these numbers.
- **Value does not equal price**: EV is only as good as the value column; vendor trash
  value ≠ market value != crafting value.
- **Zero or negative weights** exit 2; weights are relative, but they must be positive.
- **Rounding**: pull counts are ceilings of the exact log formula, so 50% lists the
  first pull count that reaches at least 50%, not the expected-count median.
- **"1-in-N" is not probability in N pulls**: 1-in-20 does not mean guaranteed in 20
  pulls; the 50/90/99 columns are the honest answer.

## Verify

```bash
python3 scripts/loot_table.py --self-test
```

Asserts 90/10 weights give 0.9/0.1 probabilities, the 10% drop needs 7 pulls for 50%,
a 2% drop needs 35, a single-outcome table has probability 1.0, EV = 19.0 for the
fixture, and rows sort by probability descending.
