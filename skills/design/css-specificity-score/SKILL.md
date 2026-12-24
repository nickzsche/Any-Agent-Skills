---
name: css-specificity-score
description: Use when two CSS rules target the same element and you need to know which one wins or why a style is being overridden.
---

# CSS Specificity Score

Scores each selector as `(ids, classes+attributes+pseudo-classes, types+pseudo-elements)`
and lists them side by side so the winning rule is visible. It does not
evaluate the cascade beyond specificity: `!important`, inline `style`, layers
and source order still apply and are not modelled.

## When to use

- "Why is my `.btn` colour losing to the framework's `a.nav-link`?"
- Reviewing a stylesheet for selectors that are hard to override later.
- Deciding between `.card .title` and `.card-title` by seeing the cost.

## Inputs

- Selectors as arguments, or `--list file` with one per line.
- Optional `--json`.

## Steps

1. Collect the competing selectors from DevTools (the Styles pane shows each
   rule's selector) or from the stylesheet.
2. Run `python3 scripts/specificity.py "sel A" "sel B"`.
3. Compare tuples left to right: higher `ids` wins, then classes, then types.
   Equal specificity → the later rule in source order wins.
4. If the losing rule is yours, raise its specificity by adding a class, or
   lower the winner's by replacing an id selector with a class.

## Expected output

One line per selector with its specificity tuple.

## Worked example

```bash
$ python3 scripts/specificity.py "#nav .item:hover a" ".item a" "a"
selector                                 specificity
#nav .item:hover a                       (1, 2, 1)
.item a                                  (0, 1, 1)
a                                        (0, 0, 1)
```

`#nav .item:hover a` wins on the id column alone; `.item a` beats plain `a`
on the class column.

## Failure cases

- **Rule still loses despite higher specificity**: check for `!important` on
  the other rule, an inline `style` attribute, or `@layer` ordering — none of
  which this score includes.
- **`:is()` / `:not()`**: the pseudo-class itself counts as a class and its
  most specific argument is added; `:where()` always counts as zero. The
  tokenizer handles simple arguments only — deeply nested functional
  pseudos are approximated.

## Verify

`python3 scripts/specificity.py --self-test` prints `specificity: self-test passed`.
