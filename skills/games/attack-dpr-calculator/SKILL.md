---
name: attack-dpr-calculator
description: Use when comparing D&D 5e attack options by average damage per round with advantage and crits.
---

# Attack DPR Calculator

Computes expected damage per attack from attack bonus, target AC, a NdM+K
damage expression, advantage mode and crit threshold. Single attack, no
resistances, no extra attacks — multiply for multi-attack.

## When to use

- Choosing between two weapons, a spell attack vs a cantrip, or Sharpshooter
  on/off.
- Checking whether advantage or expanded crit range is worth a feat.

Not for: saving-throw spells, bonus-action attacks, half-damage-on-miss
(Eldritch Blast vs. Magic Missile needs miss value = 0).

## Inputs

- `--bonus` total attack bonus.
- `--ac` target AC (use a typical AC for the campaign, 13–15 at low levels).
- `--damage` `NdM+K` (e.g. `1d8+3`, `2d6`, `d4-1`); crits roll all dice twice.
- `--mode` normal | advantage | disadvantage.
- `--crit-lower` d20 result that is a crit (20 default, 19 for Champion).
- Optional `--json`.

## Steps

1. Write each option's bonus and damage (add GWM/Sharpshooter −5/+10 by hand:
   bonus −5, damage +10).
2. Run `python3 scripts/dpr.py` for each option against the same AC.
3. Pick the higher DPR; if within ~5 %, pick on non-DPR grounds (range,
   resources, resistances).
4. Re-run at a higher AC — advantage and +hit effects scale with AC.

## Expected output

Hit and crit chance, average damage on a hit and a crit, and DPR.

## Worked example

```bash
$ python3 scripts/dpr.py --bonus 5 --ac 15 --damage 1d8+3
attack +5 vs AC 15 (normal), damage 1d8+3
hit chance        55.0 %  (crit 5.0 %)
avg damage        7.50 hit / 12.00 crit
DPR               4.35
```

A longsword at +5 for 1d8+3 does 4.35 DPR against AC 15. With advantage it
rises to 6.42, which beats swapping to a d10 weapon (4.95) — so Help or
Prone is the bigger win.

## Failure cases

- **Damage on a miss** (Magic Missile, Eldritch Blast with Aberrant Mind Tasha's
  mind whip?) — this model treats a miss as 0; auto-hit options need their
  damage × 1 computed separately.
- **Crit range + advantage multiply**: 19–20 with advantage crits ~19 %, far
  more than either alone — trust the number, not intuition.

## Verify

`python3 scripts/dpr.py --self-test` prints `self-test ok`.
