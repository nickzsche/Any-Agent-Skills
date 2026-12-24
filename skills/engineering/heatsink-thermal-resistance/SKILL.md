---
name: heatsink-thermal-resistance
description: Use when sizing a passive plate heat sink for a component and you need an estimated sink temperature and margin against the junction limit before buying a part.
---

# Heatsink Thermal Resistance

Estimates a natural-convection finned heat sink's thermal resistance and the resulting component
temperature, then reports the margin to the maximum. A quick sanity check that a passive sink is
plausible before a datasheet lookup or a thermocouple measurement.

## When to use

- Choosing between two off-the-shelf sinks for a voltage regulator or LED.
- Checking whether a project needs a fan instead of a passive sink.
- Estimating how hot a case will get inside an enclosure.

Not for: forced-air sinks, heat pipes, radiative cooling, or final sign-off (measure it).

## Inputs

- `--power`: heat to dissipate, watts.
- `--tmax`: maximum component temperature, °C.
- `--tamb`: ambient temperature, °C, default 25.
- `--area`: base plate area, m² (for a 100 × 100 mm plate use 0.01).
- `--height`: fin height, m.
- `--fins`: number of fins.
- `--r-jc`: junction-to-case resistance, °C/W, default 0 (include it for CPUs and power parts).
- `--r-interface`: case-to-sink pad resistance, °C/W, default 0.5.

## Steps

1. **Read** the power dissipation and the junction limit from the datasheet.
2. **Measure** the sink's base area, fin height and fin count.
3. **Run**:

   ```bash
   python3 scripts/heatsink_thermal.py --power 12 --tmax 85 --tamb 40 --area 0.01 --height 0.03 --fins 10
   ```

4. **Read** the margin: negative is a fail, under 10 °C is tight.

## Expected output

```
Heat sink resistance: 0.79 C/W
Sink surface temperature: 49.5 C
Estimated component temperature: 55.5 C (limit 85 C)
Margin: +29.5 C
OK
```

Exit status: 0 when within the limit, 1 when over, 2 on bad input.

## Worked example

```bash
$ python3 scripts/heatsink_thermal.py --power 12 --tmax 85 --tamb 40 --area 0.01 --height 0.03 --fins 10
Heat sink resistance: 0.79 C/W
Sink surface temperature: 49.5 C
Estimated component temperature: 55.5 C (limit 85 C)
Margin: +29.5 C
OK
$ echo $?
0
```

Raising the load to 30 W on a 4-fin sink of the same size pushes the component to 94 °C and
prints `FAIL`, exit 1:

```
$ python3 scripts/heatsink_thermal.py --power 30 --tmax 85 --tamb 40 --area 0.01 --height 0.03 --fins 4
Heat sink resistance: 1.30 C/W
Sink surface temperature: 79.1 C
Estimated component temperature: 94.1 C (limit 85 C)
Margin: -9.1 C
FAIL: add fins, area, or airflow
```

## Failure cases

- **Horizontal vs vertical orientation**: the model assumes vertical fins in still air; a
  horizontal plate runs hotter.
- **Enclosures**: recirculating air raises the effective ambient; pass the internal temperature
  as `--tamb`, not the room temperature.
- **Interface resistance ignored**: omitting `--r-interface` for a bare metal contact is fine;
  for a sil-pad it underestimates the component temperature by several degrees.
- **Zero area**: `--area 0` → exit 2.

## Verify

```bash
python3 scripts/heatsink_thermal.py --self-test
```

Asserts that more fins lower resistance and temperature, that doubling power more than doubles
the temperature rise, and the zero-delta edge case.
