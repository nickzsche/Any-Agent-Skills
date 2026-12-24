---
name: recipe-scale-convert
description: Use when a recipe must be scaled for a different serving count or pan batch. Multiplies leading ingredient quantities exactly as fractions, leaving method and non-numeric lines untouched.
---

# Recipe Scale Convert

Doubling a recipe by hand turns 1 1/2 cups into 3/4 or 7/8 depending on the day. This
scales lines whose first token is a number, fraction or mixed fraction using exact
rational arithmetic, formats the result back to a usable fraction, and passes every
other line through unchanged.

## When to use

- Cooking for 6 from a recipe written for 4, or halving a batch.
- Scaling a bulk recipe up/down (spice blends, dough, sauces).
- Converting a recipe file saved for a different yield.
- Checking quantities before a shopping list.

Not for: adjusting baking time/temperature (those do not scale linearly), converting
units (cups to grams needs ingredient density), or parsing ingredient lists with
quantities in the middle of the line ("salt to taste, 1 pinch" is left unchanged).

## Inputs

- A plain-text recipe file, one ingredient per line, quantity first:
  `200 g flour`, `1 1/2 cups milk`, `1/2 tsp salt`, `2 eggs`, `1,5 kg potatoes`, `1-2 tsp cinnamon`.
- Either a scale `--factor` or the pair `--servings` and `--from`.

## Steps

1. **Put the ingredients at the start of their lines** (a title or header line is fine;
   it has no leading number and passes through).
2. **Scale by servings** (preferred — no mental math on the factor):

   ```bash
   python3 scripts/recipe_scale.py examples/recipe.txt --servings 6 --from 4
   ```

   Or by direct factor: `--factor 1.5` or `--factor 0.5`.
3. **Read the scaled output**. Fractions are shown as mixed numbers when the denominator
   is 16 or smaller, decimals otherwise; lines without a leading number are copied.
4. **Round to practical measures** for the kitchen where needed (e.g. 2 1/4 cups is
   easy; 7/16 cup is not — use grams on a scale for those).
5. **Save as a new file** rather than overwriting the original:

   ```bash
   python3 scripts/recipe_scale.py examples/recipe.txt --factor 2 > recipe-2x.txt
   ```

## Expected output

```
Pancakes (serves 4)
300 g flour
2 1/4 cups milk
3 eggs
3/4 tsp salt
1 1/2-3 tsp cinnamon
Butter for the pan
```

## Worked example

`examples/recipe.txt` is written for 4 servings; scaling to 6 multiplies every leading
quantity by 6/4 = 3/2:

```bash
$ python3 scripts/recipe_scale.py examples/recipe.txt --servings 6 --from 4
Pancakes (serves 4)
300 g flour
2 1/4 cups milk
3 eggs
3/4 tsp salt
1 1/2-3 tsp cinnamon
Butter for the pan
```

200 g × 1.5 = 300 g; 1 1/2 cups × 1.5 = 2 1/4 cups; 1/2 tsp × 1.5 = 3/4 tsp; the range
1-2 tsp becomes 1 1/2-3 tsp (both ends scale). The
"serves 4" header is text and is not rewritten — update it yourself if you save the file.

## Failure cases

- **Baking time and pan size do not scale**; only ingredient quantities do. Keep oven
  temperature and adjust time by feel/instrument, not by factor.
- **Quantities not at line start** ("2 cloves garlic, minced" works; "Garlic — 2 cloves"
  does not) are left as-is. Reorder the line or edit by hand.
- **Ranges** ("1-2 tsp", "1 1/2–2 cups") scale both ends. A range written with words
  ("1 to 2 tsp") is not recognised: only the `1` scales. Rewrite it as `1-2` first.
- **Units that do not scale cleanly** (eggs: 3 eggs × 1.5 = 4.5 eggs) print `4 1/2 eggs`;
  round by hand — you cannot use half an egg without beating it.
- **Decimal commas** (`1,5`) are accepted, but a comma-separated line like `1, 2` parses
  as a decimal and prints oddly; keep one ingredient per line.
- **Zero or negative factor** exits 2 with `error: scale factor must be positive`.
- **Spice, salt and leavening do not scale perceptually**: 2× chilli tastes more than twice
  as hot and 2× yeast over-proofs. Scale those to the lower end (about 1.5× for a
  doubled batch) and taste.
- **Cooking time follows thickness, not volume**: a doubled stew in a wider pot may take
  the same time; a doubled loaf in a deeper tin takes longer. Check doneness with a
  thermometer, never by multiplying the time.

## Verify

```bash
python3 scripts/recipe_scale.py --self-test
```

Asserts mixed-fraction and comma-decimal parsing, `200 g × 1.5 = 300 g`,
`1 1/2 cups × 2 = 3 cups`, `1/2 tsp × 2 = 1 tsp`, half-multiplication of a mixed number
to `3/4`, range scaling on both ends, the >16-denominator decimal fallback, a malformed
`1/0` passing through unchanged, and that non-numeric lines are unchanged.
