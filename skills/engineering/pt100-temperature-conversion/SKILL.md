---
name: pt100-temperature-conversion
description: Use when a Pt100 RTD resistance reading in ohms must be converted to a temperature in Celsius, or a target Celsius value must be turned into the expected Pt100 resistance.
---

# Pt100 Temperature Conversion

Converts between Pt100 (IEC 60751) RTD resistance and temperature using the
Callendar-Van Dusen equation in both directions. It does not handle thermocouples,
NTC thermistors or Pt1000 sensors — scale the result by 10 for Pt1000.

## When to use

- A PLC, data logger or ADC reports a Pt100 reading in ohms and you need °C.
- You want to sanity-check a sensor: does 109.7 Ω really mean 25 °C?
- You need the expected resistance at a calibration point (0 °C, 100 °C).

Not for: 2/3/4-wire lead-resistance compensation (subtract the lead resistance
before converting) or accuracy budgets — this is the ideal curve, no self-heating.

## Inputs

- `--ohms` measured resistance, or `--celsius` target temperature (one required).
- Optional `--json`.

## Steps

1. Read the resistance in ohms (after any lead-wire compensation).
2. Run `python3 scripts/pt100.py --ohms <value>`.
3. If the result is `-200..850 °C` range-bound, it is valid; otherwise the script rejects it.
4. To check a calibration point, run with `--celsius` and compare to your reference.

## Expected output

One line `<ohms> ohm = <celsius> C` with two decimals, or the same fields as JSON.

## Worked example

```bash
$ python3 scripts/pt100.py --ohms 109.73
109.73 ohm = 24.99 C
$ python3 scripts/pt100.py --celsius 26
110.12 ohm = 26.00 C
```

A reading of 109.73 Ω is just under 25 °C — close enough that the sensor is
probably fine; a 5 °C error would be a different resistance by about 2 Ω.

## Failure cases

- **Resistance outside 18.52–390.48 Ω** raises `ValueError`; that is outside the
  −200…850 °C range, so the probe is likely open or shorted.
- **Lead resistance unaccounted for** reads high by roughly 0.4 °C per Ω of lead
  on a 2-wire probe; use 3- or 4-wire for accurate readings.
- **Self-heating** from the excitation current is not modelled; keep current
  ≤ 1 mA.
- **Pt1000 confused for Pt100** gives readings about 10× too hot; check the
  part number.

## Verify

```bash
python3 scripts/pt100.py --self-test
```

Checks the 0 °C, 100 °C and −10 °C reference resistances, round-trips six
temperatures through resistance and back within 1e-6 °C, and rejects an
out-of-range resistance.
