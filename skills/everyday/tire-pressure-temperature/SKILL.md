---
name: tire-pressure-temperature
description: Use when adjusting cold tire pressure for a different ambient temperature than the placard specifies.
---

# Tire Pressure Temperature

Converts a placard (door-jamb) cold pressure, specified at a reference
temperature, into the pressure to set in a colder or warmer garage. Uses the
common rule of thumb of about 1 psi per 10 °F (≈1 psi per 5.5 °C) of ambient
change. It does not model tire heating from driving, altitude, nitrogen fill
or per-vehicle load tables — those need the manufacturer's chart.

## When to use

- Placard says 35 psi but it is −5 °C outside: what should the gauge read
  when filling cold in the garage?
- A car was filled in a heated shop; will the TPMS light come on outside?
- Comparing summer and winter cold-fill targets.

Not for: hot pressures after driving (add the ~4 psi heat rise separately),
track-day pressure setup, or load-range-specific truck pressures.

## Inputs

- `--placard-psi` the cold pressure printed on the door jamb.
- `--placard-temp-c` reference temperature, default 20 °C (industry norm).
- `--ambient-c` current cold ambient (overnight low or shaded garage).
- Optional `--json`.

## Steps

1. Read the placard pressure and note its reference temperature (usually
   20 °C / 68 °F).
2. Measure the cold ambient in the shade, before driving.
3. Run the script with those values.
4. Fill to the printed target with a decent gauge; re-check after the first
   drive of the day only to confirm the gauge, not to bleed hot pressure.

## Expected output

Temperature delta in psi, the corrected cold-fill target in psi (plus kPa
and bar), and a note when the ambient is extreme.

## Worked example

```bash
$ python3 scripts/tire_pressure.py --placard-psi 35 --ambient-c -5
Cold-fill target for -5 °C ambient
placard          35 psi @ 20 °C
temperature Δ    -4.5 psi
set to           30.5 psi  (210 kPa, 2.10 bar)
```

Filling to 30.5 psi in a −5 °C garage gives the same true inflation as 35 psi
at 20 °C; as the tire warms to normal operating temperature the pressure
climbs back to the placard value. Filling to the full 35 psi cold at −5 °C
means the tire runs over-inflated once it warms up.

## Failure cases

- **Filling to the placard number in cold weather** over-inflates once the
  tire warms: the placard already assumes 20 °C.
- **Extreme ambient** (above 35 °C or below −30 °C) prints a note — the rule
  of thumb drifts and a 10-minute re-check is wise.
- **Non-positive placard pressure** raises `ValueError`.
- **Gauge in bar or kPa**: convert first; the script prints all three units
  but only accepts psi input.

## Verify

```bash
python3 scripts/tire_pressure.py --self-test
```

Checks −5 °C → −4.5 psi / 30.5 psi, no change at the reference temperature,
+20 °C → +3.6 psi, and rejection of a zero placard pressure.
