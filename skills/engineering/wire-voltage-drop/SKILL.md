---
name: wire-voltage-drop
description: Use when sizing an electrical wire run and checking voltage drop stays under a limit.
---

# Wire Voltage Drop

Computes the voltage dropped along a copper or aluminum AWG wire run from the
current, one-way length, wire size, system voltage and phase configuration
(`dc`, `1ph`, `3ph`), using 75 °C resistance tables. Flags runs above the limit
(default 3 %). It is a sizing check, not a code-compliance or ampacity tool.

## When to use

- A long 120 V circuit and you want to confirm 14 AWG is too small.
- Sizing a subpanel feeder, EV charger run, or 3-phase motor circuit.
- Deciding when to bump one AWG size (voltage drop, not current, is the reason).
- Sanity-checking a quote or a run before ordering cable.

Not for: ampacity/breaker sizing (use the tables in your electrical code),
conduit fill, temperature derating, or metric mm² wire (AWG only). Resistance
values are 75 °C, DC/single-phase uses 2× length, three-phase uses √3× length.

## Inputs

- `--amps` load current (for motors, use the FLA from the nameplate).
- `--length-ft` one-way run length in feet.
- `--awg` wire size: `14`..`4`, or `1/0`, `2/0`, `3/0`, `4/0`.
- `--voltage` nominal system voltage (120, 240, 480...).
- `--system dc|1ph|3ph` (default `1ph`).
- `--material copper|aluminum` (default copper).
- `--max-drop` percent limit (default 3, branch-circuit rule of thumb).

## Steps

1. Run the calculation with the candidate wire size.
2. If the result is FAIL, step the AWG up (lower number) and re-run until PASS.
3. Compare the drop `%` against your local rule: 3 % branch, 5 % total is the
   common split; pass `--max-drop 5` for a feeder/combined run.
4. For 3-phase use `--system 3ph`; three-phase doubles the useful power for a
   similar drop, so the √3 factor matters.
5. Aluminum needs roughly two sizes larger than copper for the same drop —
   the script uses an aluminum table; compare both if cost matters.

## Expected output

Wire label, run and multiplier, resistance, drop in volts and percent, limit,
and a PASS/FAIL result line. Exit 0 on PASS, 1 on FAIL.

## Worked example

```bash
$ python3 scripts/voltage_drop.py --amps 15 --length-ft 100 --awg 14 --voltage 120
wire             14 AWG copper
run              100 ft, 1ph (x2.000)
resistance       3.07 ohm/1000 ft
voltage drop     9.21 V (7.67%)
limit            3%
result           FAIL
```

Re-running with `--awg 10` drops the resistance to 1.21 Ω/kft and the drop to
3.63 V (3.02 %) — still just over; `--awg 8` gives 2.29 V (1.91 %) and passes. Shows why
a 15 A tool 100 ft from the panel typically ends up on 10–12 AWG.

## Failure cases

- **Unsupported AWG**: `--awg 16` or `--awg 250` errors with `AWG ... not in
  copper table` and lists supported sizes; exit 1.
- **Metric wire** (`2.5 mm²`) is not converted; look up the AWG equivalent.
- **Temperature**: table is 75 °C only; a 60 °C or 90 °C table differs by about
  ±10 % of resistance. For conservative results at high ambient, stay with 75 °C.
- **One-way length**: pass the one-way distance; the script applies the 2× or
  √3 multiplier itself. Doubling the length by hand double-counts.
- **Power factor**: AC impedance for large conductors includes reactance; this
  uses DC resistance, so long runs (hundreds of feet) of large cable read
  slightly optimistic.
- **12 V DC runs**: the same formula applies but the percent limit is far
  tighter (3 % of 12 V is 0.36 V); expect multiple FAIL results.

## Verify

```bash
python3 scripts/voltage_drop.py --self-test
```

Checks AWG parsing (`1/0`, `4/0`, plain), the 15 A/100 ft/14 AWG copper result
(9.21 V, FAIL), a 20 A/50 ft/12 AWG/240 V PASS, a 3-phase value against the √3
formula, an aluminum case, and rejection of an unsupported AWG.
