---
name: discount-stack-price
description: Use when a price has several stacked coupons or discounts and you need the final amount, showing each step and the effective total percentage saved.
---

# Discount Stack Price

Applies a list of percentage and fixed-amount discounts to a price in order and shows the price
after each step. Percentages compound on the running total, so the order of the coupons changes
the result; the output makes that visible.

## When to use

- Checking what a customer actually pays when a promo code, a member discount and a voucher combine.
- Comparing two coupon orderings to see which is cheaper for the shopper.
- Verifying a checkout page's total by hand.

Not for: tax, shipping, buy-one-get-one rules, or loyalty points.

## Inputs

- `--price`: the list price.
- `--discounts`: comma list such as `10%,20%,5`. `N%` is a percentage off the current price;
  a bare number is a fixed amount off.

## Steps

1. **Write the discounts in the order the shop applies them** (percentage first unless stated otherwise).
2. **Run**:

   ```bash
   python3 scripts/discount_stack.py --price 120 --discounts "10%,20%,5"
   ```

3. **Compare** the final line with the checkout total; a mismatch usually means a different order or a rounding rule.

## Expected output

```
List price: 120
  -   12.00  10%        -> 108.00
  -   21.60  20%        -> 86.40
  -    5.00  5 off      -> 81.40
Final: 81.40  (saved 38.60, 32.2%)
```

Exit status: 0 on success, 2 on bad input.

## Worked example

```bash
$ python3 scripts/discount_stack.py --price 120 --discounts "10%,20%,5"
List price: 120
  -   12.00  10%        -> 108.00
  -   21.60  20%        -> 86.40
  -    5.00  5 off      -> 81.40
Final: 81.40  (saved 38.60, 32.2%)
$ echo $?
0
```

Reversing the order (`5,20%,10%`) gives a different final price because the percentages apply to a smaller base.

## Failure cases

- **Order sensitivity**: `5,20%` and `20%,5` on 100 give 72.00 and 70.00; use the order the shop documents.
- **Fixed amount larger than the price**: the price floors at 0.00, never negative.
- **Percentage above 100**: `110%` → exit 2.
- **Rounding**: each step rounds half-up to two decimals; shops that round only at the end can differ by a cent.

## Verify

```bash
python3 scripts/discount_stack.py --self-test
```

Asserts the worked example, order sensitivity, the zero floor, a 100% discount, and rejection of malformed inputs.
