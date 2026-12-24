---
name: battery-runtime-estimate
description: Use when a battery bank, power station, UPS or laptop needs a runtime estimate under a known load, or a recharge time at a known charger wattage. Applies a usable-capacity cutoff and conversion efficiency.
---

# Battery Runtime Estimate

Nameplate watt-hours overstate what you can use: the inverter wastes some power and
most packs reserve the last few percent. This applies both and gives runtime, plus
recharge time if you say how the battery is charged.

## When to use

- Sizing a power station or UPS for a router, fridge, CPAP or laptop during an outage.
- Checking whether a solar generator covers a night, or a campsite weekend.
- Estimating how long a battery recharges from a wall adapter, solar panel or car port.
- Comparing two batteries with different watt-hour and efficiency claims.

Not for: varying loads over time (split the load into constant segments and sum),
lithium capacity fade (derate `--wh` by the age), or peak/surge watts above the
inverter rating (that is an inverter sizing problem).

## Inputs

- `--wh`: battery capacity in watt-hours (the nameplate value).
- `--watts`: constant load in watts.
- `--efficiency`: conversion efficiency as a fraction, default 1.0 (an inverter is ~0.85–0.9).
- `--cutoff`: usable fraction of capacity, default 1.0 (0.8–0.9 is typical).
- `--charge-watts` and `--from`: charger power and starting state of charge (%) for a recharge estimate.

## Steps

1. **Find the capacity** on the label or spec sheet in Wh. If it lists only mAh and volts,
   multiply and divide by 1000 (`20,000 mAh × 3.7 V = 74 Wh` — not the 3.7 V cell voltage
   times the mAh of a 5 V USB pack's marketing number).
2. **Average the load**: a fridge cycles, so use the daily Wh divided by 24, not the
   compressor's rated watts.
3. **Set efficiency and cutoff** for your hardware; defaults of 1.0 are optimistic.
4. **Run**:

   ```bash
   python3 scripts/battery_runtime.py --wh 500 --watts 60 --efficiency 0.9 --cutoff 0.9 --charge-watts 100 --from 20
   ```

5. **Compare** the runtime to your need with at least 20% headroom; if it is close, rerun
   with `--efficiency 0.85` to see the pessimistic case.

## Expected output

```
Battery: 500 Wh, usable 450 Wh (cutoff 90%)
Load: 60 W at 90% conversion efficiency
Runtime: 6.75 h (6h 45m)
Recharge from 20% at 100 W: 4.44 h (4h 27m)
```

Exit status: 0 on success, 2 on invalid inputs (non-positive capacity or load,
efficiency or cutoff outside (0, 1], state of charge outside [0, 100)).

## Worked example

A 500 Wh power station runs a 60 W router and modem through an inverter, 90% efficient,
with a 10% reserve. It is at 20% and the wall charger is 100 W:

```bash
$ python3 scripts/battery_runtime.py --wh 500 --watts 60 --efficiency 0.9 --cutoff 0.9 --charge-watts 100 --from 20
Battery: 500 Wh, usable 450 Wh (cutoff 90%)
Load: 60 W at 90% conversion efficiency
Runtime: 6.75 h (6h 45m)
Recharge from 20% at 100 W: 4.44 h (4h 27m)
```

About 6.75 hours of routing, and roughly 4.5 hours to refill from 20%. A 20% safety
margin means planning for ~5.4 hours. Drop the modem (say 10 W) and the load falls to
50 W: rerun to see the runtime climb to 8.1 hours.

## Failure cases

- **mAh at the wrong voltage**: 20,000 mAh × 5 V gives 100 Wh, but the cells are 3.7 V, so
  the real capacity is 74 Wh. Use the cell voltage.
- **Cyclic load treated as constant**: a fridge drawing 150 W with a 33% duty cycle is a
  50 W average; using 150 W understates runtime threefold.
- **Charger rating vs actual input**: laptops and power stations throttle charging; the
  label's 100 W may arrive as 60 W. Recharge times are best case.
- **Efficiency above 1 or cutoff above 1**: rejected with exit 2.
- **Peaking loads**: a 1000 W inverter can start a motor that averages 100 W; the runtime
  is fine, but check surge separately.

## Verify

```bash
python3 scripts/battery_runtime.py --self-test
```

Asserts runtime 6.75 h for the worked example, 2 h for a 100 Wh pack at 50 W, recharge
of 4 h from 20% at 100 W, near-zero time from 99.9%, and that zero capacity, zero load,
efficiency 1.5, zero charge power and a 100% start all raise.
