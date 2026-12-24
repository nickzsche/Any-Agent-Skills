---
name: fuel-trip-cost
description: Use when a car trip needs a fuel cost estimate, a per-person split, or a comparison with tolls included. Uses distance, consumption in litres per 100 km and fuel price.
---

# Fuel Trip Cost

Fuel is distance × consumption × price; most people forget the tolls and the per-person
split that decides whether driving beats a bus. This computes both from the numbers on
the trip planner and the pump.

## When to use

- Budgeting a road trip or a weekly commute.
- Splitting fuel and tolls between passengers.
- Comparing a petrol car against a diesel one with different consumption.
- Deciding between two routes: shorter with tolls, or longer without.

Not for: electric vehicles (use consumption in kWh/100 km and an electricity price; the
math is identical), depreciation or wear (add a per-km rate yourself if needed).

## Inputs

- `--km`: one-way or round-trip distance in kilometres.
- `--l-per-100km`: the car's real consumption, not the brochure figure.
- `--price`: fuel price per litre.
- `--tolls`: total tolls for the route (default 0).
- `--passengers`: people sharing the cost (default 1).
- `--currency`: label only, default TRY.

## Steps

1. **Use real consumption**: fill the tank, drive, fill again and divide litres by
   distance × 100. Brochure numbers are 10–20% lower than real life.
2. **Add the tolls** from the route planner (HGS/fastag/etc.).
3. **Run**:

   ```bash
   python3 scripts/fuel_trip.py --km 420 --l-per-100km 6.5 --price 44.5 --passengers 2 --tolls 300
   ```

4. **Read the per-person line** for the go/no-go, and the fuel line for the budget.

## Expected output

```
Fuel needed:   27.3 L
Fuel cost:     1,214.85 TRY
Tolls:         300.00 TRY
Trip total:    1,514.85 TRY
Per person (2): 757.43 TRY
```

Exit status: 0 on success, 2 on invalid inputs (negative distance, consumption, price or
tolls; fewer than one passenger).

## Worked example

Istanbul to Ankara is about 420 km one way, the car uses 6.5 L/100 km, petrol is 44.5
per litre, tolls are 300, and two people share:

```bash
$ python3 scripts/fuel_trip.py --km 420 --l-per-100km 6.5 --price 44.5 --passengers 2 --tolls 300
Fuel needed:   27.3 L
Fuel cost:     1,214.85 TRY
Tolls:         300.00 TRY
Trip total:    1,514.85 TRY
Per person (2): 757.43 TRY
```

The trip costs about 1,515, or 757 each. A bus at 600 is cheaper per person but takes
longer; driving alone makes it 1,515 against 600. Double `--km` for the round trip.

## Failure cases

- **Highway vs city consumption**: 6.5 L/100 km is a highway figure; city driving might be
  9. Rerun with the pessimistic number before committing.
- **Round trip entered as one way**: fuel doubles, tolls often double; pass the full
  distance and full tolls.
- **Passengers 0**: rejected with exit 2; use 1 for solo.
- **Wrong price unit**: price per US gallon with litres gives a 3.8× error. Convert
  first (price per gallon ÷ 3.785).
- **Ignoring parking, food, depreciation**: this covers fuel and tolls only.

## Verify

```bash
python3 scripts/fuel_trip.py --self-test
```

Asserts 27.3 L and 1,214.85 fuel for the worked example, total 1,514.85 with 300 tolls,
per-person 757.43 for two, a 100 km / 5 L / 20 price trip costing exactly 100, and that
negative distance and zero passengers raise.
