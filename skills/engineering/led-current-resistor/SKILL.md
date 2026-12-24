---
name: led-current-resistor
description: Use when wiring an LED and you need the series resistor value and wattage.
---

# LED Current Resistor

Picks the E24 series resistor that keeps an LED (or a string of LEDs) at or
below a target current from a fixed supply, and sizes the resistor's power
rating with a 2× safety margin. It does not handle PWM dimming, current
sources, or battery voltage sag — it assumes a stiff supply.

## When to use

- Blinking an indicator from 3.3 V, 5 V or 12 V and you do not want to cook it.
- Driving several LEDs in series and checking the supply is high enough.
- Choosing a resistor package (0805 vs 1206) from the dissipated power.

Not for: high-power LEDs (use a constant-current driver), AC mains, or
battery-powered circuits where the supply droops.

## Inputs

- `--supply-v` supply voltage.
- `--forward-v` LED forward voltage per LED (from the datasheet, e.g. 2.0 red,
  3.2 white).
- `--current-ma` target current in milliamps.
- `--count` LEDs in series (default 1).
- Optional `--json`.

## Steps

1. Read the forward voltage and rated current off the LED datasheet.
2. Run the script. It computes the ideal resistor, then rounds **up** to the
   nearest E24 value so the LED never sees more current than requested.
3. Use the printed `rating (2x)` as the minimum wattage when ordering.
4. If the forward drop of the whole string is at or above the supply, the
   script refuses — run the LEDs in parallel (one resistor each) or raise the
   supply.

## Expected output

Ideal and chosen resistance, the actual current the E24 part will pass, the
power dissipated in the resistor, and the recommended rating.

## Worked example

```bash
$ python3 scripts/led_resistor.py --supply-v 12 --forward-v 3.2 --current-ma 350
LED series resistor
supply            12.0 V
LED drop          3.2 V
across resistor   8.8 V
ideal resistor    25.14 ohm
E24 chosen        27.0 ohm
actual current    325.93 mA
resistor power    2.8681 W
rating (2x)       10.0 W
```

A 1 W LED on 12 V needs a 27 ohm part rated at least 10 W — a quarter-watt
resistor here would burn. If that is unacceptable, use a driver or more LEDs
in series to drop the voltage.

## Failure cases

- **String too long**: three 3.2 V LEDs on a 9 V supply → `ValueError: forward
  drop 9.6V >= supply 9V`. The LEDs will not light at all.
- **Datasheet tolerance**: forward voltage varies ±0.1–0.2 V between parts; the
  actual current differs a few percent from the printed value.
- **Rounding up is one-sided**: the chosen E24 value never exceeds the target
  current, so the LED is always slightly dimmer than asked.
- **Temperature**: LED forward voltage drops as the LED warms, raising current.
  Leave headroom by targeting 80 % of the rated current.

## Verify

```bash
python3 scripts/led_resistor.py --self-test
```

Checks the 5 V / 2.0 V / 20 mA case → 150 ohm, the 12 V / 350 mA case → 27 ohm
and a 10 W rating, a three-LED string, and rejection of an impossible string.
