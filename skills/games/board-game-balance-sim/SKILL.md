---
name: board-game-balance-sim
description: Use when checking whether a board game's factions or decks are balanced by simulating matches.
---

# Board Game Balance Sim

Simulates round-based matches between two simplified "factions" (power curve
over N rounds, plus randomness) and reports each side's win rate, average
margin and a verdict. Use it to spot an overpowered faction before playtesting
with humans. It is a coarse model — real balance comes from the table.

## When to use

- You have two factions/decks/classes with different ramp profiles and want a
  quick "is this obviously broken?" number.
- Tuning a starting-resource handicap.
- Comparing a proposed nerf to the current values.

Not for: multi-player politics, hidden information, or anything where the
interaction itself is the balance problem.

## Inputs

- `--a-power` comma list: faction A's per-round power values.
- `--b-power` comma list: faction B's per-round power values.
- `--noise` random swing per round (default 1.0).
- `--games` number of simulated games (default 20000).
- Optional `--seed` for reproducible runs, `--json`.

## Steps

1. Write each faction's expected power per round as a list (round 1 first).
   Early-rush = front-loaded, control = back-loaded.
2. Run the script with the same number of rounds for both sides.
3. Read `win rate`: 45–55 % is balanced, 55–60 % needs a second look, above
   60 % is a real problem.
4. Change one variable (a power value, starting handicap) and re-run; keep
   the change that brings the win rate closest to 50 %.
5. Confirm with 5–10 real playtests — the sim has no psychology.

## Expected output

Win rates for each side, average margin (positive = A ahead) and a verdict.

## Worked example

```bash
$ python3 scripts/balance_sim.py --a-power 5,6,7,8,9 --b-power 8,7,7,6,5 --seed 1
Faction A (ramp) vs B (rush), 20000 games, noise 1.0
A wins 81.3 %   B wins 18.7 %   avg margin +2.0
verdict: A dominant
```

A ramping faction against a rushing one is **not** close: the ramp wins
81.3 % — the late-game power 9 overwhelms B's early lead. Dropping A's last
value to 7 (`--a-power 5,6,7,8,7`) lands exactly at 50.0 %, so the final-round
spike is the balance lever.

## Failure cases

- **Different list lengths** raise `ValueError` — the model needs equal rounds.
- **Noise far larger than power differences** (e.g. `--noise 10`) drives
  every matchup to ~50 % and the verdict becomes meaningless.
- **Win rate within 45–55 % but margin huge** means the wins are blowouts
  either way; check the margin before trusting "balanced".
- **Non-numeric or negative power values** raise `ValueError`.

## Verify

```bash
python3 scripts/balance_sim.py --self-test
```

Checks that identical factions land near 50 %, that a strictly stronger
faction wins >90 %, and that unequal list lengths are rejected.
