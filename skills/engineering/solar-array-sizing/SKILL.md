---
name: solar-array-sizing
description: Use when sizing a rooftop or off-grid PV array from daily energy use and peak sun hours.
---

# Solar Array Sizing

Estimates the DC array size, panel count, daily/annual energy output and a
suggested inverter rating from a daily kWh demand, peak sun hours and a system
derate. It is a first-pass sizing check, not a shading, string-design or
financial analysis.

## When to use

- A household or small site knows its daily kWh load and local peak sun hours
  and wants to know how many panels are needed.
- Sanity-checking a quote: does the proposed 3 kW array actually cover a
  10 kWh/day load in winter?
- Comparing panel wattages (400 W vs 550 W) for the same array target.
- Estimating annual generation for a payback sketch.

Not for: string voltage and inverter MPPT matching, battery bank sizing,
shading or irradiation modelling (use a site tool or PVGIS for monthly data),
or grid interconnection rules. The derate default (0.78) is a generic
combined loss; replace it with the design's real losses if known.

## Inputs

- Daily energy demand in kWh (`--daily-kwh`).
- Peak sun hours per day (`--peak-sun-hours`), the standard 4–5 for many
  temperate locations; use the worst month for off-grid.
- Combined derate (`--derate`, default 0.78): soiling, wiring, temperature,
  inverter and mismatch losses.
- Panel wattage (`--panel-watts`, default 400) and DC/AC ratio
  (`--dc-ac-ratio`, default 1.2).

## Steps

1. Take the daily load from a 12-month bill average (`kWh/month ÷ 30.4`), or
   sum appliance wattages × hours.
2. Look up peak sun hours for the site and the worst design month (PVGIS,
   NREL, or a local insolation table).
3. Run the script; the required DC size is `daily ÷ (sun hours × derate)`.
4. Choose the panel count it reports (it rounds up) and check the panel
   dimensions fit the roof.
5. Treat the printed output as a ceiling/lower-bound pair: annual kWh is the
   expected first-year energy before degradation and shading.
6. Compare the suggested inverter size against real inverter models; the
   DC/AC ratio can be raised for bifacial or oversize-tolerant inverters.

## Expected output

A plain-text block with daily load, sun hours, derate, required array kW DC,
panel count and array kW DC, estimated daily and annual kWh, and suggested
inverter kW AC. `--json` returns the same fields.

## Worked example

A 10 kWh/day load in a location with 4.5 peak sun hours:

```bash
$ python3 scripts/pv_sizing.py --daily-kwh 10 --peak-sun-hours 4.5
PV array sizing
daily load          10 kWh/day
peak sun hours      4.5 h/day
system derate       78%
required array      2.85 kW DC
panel count         8 x 400 W = 3.20 kW DC
estimated output    11.23 kWh/day, 4,100 kWh/year
suggested inverter  2.67 kW AC (DC/AC 1.2)
```

8 panels of 400 W give 3.2 kW DC, which at 4.5 sun hours and 0.78 derate
covers the 10 kWh/day load with about 12% headroom.

## Failure cases

- **Worst-month sizing for off-grid**: using an annual average sun-hours value
  overstates winter output and leaves the batteries short. Use the lowest
  monthly peak-sun-hours figure.
- **Shading or orientation losses** are not modelled; apply a further derate
  (0.7–0.9) when panels are not true south and unobstructed.
- **Panel rounding**: the tool rounds the count up, so a small change in panel
  wattage can flip the count by one; check roof fit on the printed array kW.
- **Zero or negative inputs** exit 2 with an error.
- **Battery charging** is not sized here; round-trip efficiency of the
  battery/inverter chain is separate from the PV derate.
- Annual output assumes no degradation; typical modules lose ~0.5%/year.

## Verify

```bash
python3 scripts/pv_sizing.py --self-test
```

The self-test asserts the 10 kWh/4.5 h case above (2.85 kW required, 8 panels,
3.2 kW array, 11.23 kWh/day, 4,100 kWh/year, 2.67 kW inverter), a second
sizing case, and that a zero load is rejected.
