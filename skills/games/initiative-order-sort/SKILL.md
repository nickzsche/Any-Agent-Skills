---
name: initiative-order-sort
description: Use when a tabletop combat needs combatants sorted into initiative order from d20 rolls and modifiers, with deterministic tie-breaking printed as a turn table.
---

# Initiative Order Sort

Takes combatants with their Dexterity modifiers and optional d20 results, adds them, and prints
a turn order table. Ties are broken by the higher modifier, then alphabetically, so every
table gets the same order for the same input.

## When to use

- Running a combat with more than a handful of NPCs and you want a clean turn list.
- Resolving ties without re-rolling or arguing.
- Pre-building initiative for a published adventure's fixed encounters.

Not for: group initiative checks (one roll per side) or tracking conditions and hit points.

## Inputs

- `--combatants`: `Name:+mod,Name:+mod,...`. Negative modifiers are written `-2`.
- `--rolls`: optional comma-separated d20 results in the same order as the combatants.
  Without it, rolls default to 10, 11, 12, ... so the output is reproducible.

## Steps

1. **Roll** a d20 per combatant (or let the script default them).
2. **Run**:

   ```bash
   python3 scripts/initiative_order.py --combatants "Orc:+1,Kobold:+3,Wizard:+2,Fighter:+1" --rolls 12,10,11,12
   ```

3. **Copy** the table into your notes; the first line acts first.

## Expected output

```
 13  Kobold            d20=10 mod=+3
 13  Wizard            d20=11 mod=+2
 13  Fighter           d20=12 mod=+1
 13  Orc               d20=12 mod=+1
```

Exit status: 0 on success, 2 on bad input (missing modifier, roll count mismatch).

## Worked example

Four combatants all tie at 13. The modifier breaks the tie: Kobold (+3) and Wizard (+2) go
first, then Fighter and Orc share +1 and are ordered alphabetically.

```bash
$ python3 scripts/initiative_order.py --combatants "Orc:+1,Kobold:+3,Wizard:+2,Fighter:+1" --rolls 12,10,11,12
 13  Kobold            d20=10 mod=+3
 13  Wizard            d20=11 mod=+2
 13  Fighter           d20=12 mod=+1
 13  Orc               d20=12 mod=+1
$ echo $?
0
```

## Failure cases

- **Wrong roll count**: four combatants, three rolls → exit 2 with a count message.
- **Missing modifier**: `Orc` alone → exit 2; every combatant needs `:+N`.
- **Negative modifiers**: `Rogue:-1` is valid; `-1` plus a roll of 3 gives total 2.
- **Duplicate names**: allowed; they are ordered by modifier, then by position in the input.

## Verify

```bash
python3 scripts/initiative_order.py --self-test
```

Asserts descending totals, modifier tie-break, alphabetical tie-break, and parse errors.
