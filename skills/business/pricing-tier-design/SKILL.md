---
name: pricing-tier-design
description: Use when a product needs two or three price tiers and the current instinct is "three plans, middle one wins". Designs tiers by capability partitions and usage fences, then checks the fences against real usage so the middle tier is chosen on purpose.
---

# Pricing Tier Design

Three tiers is not a pricing strategy, it is a layout. This works from the value metric
and the fence, and produces tiers whose middle option is preferred because the tiers above
and below make it the obvious buy — not because it is the middle row.

## When to use

- A product has one flat price and needs a self-serve ladder.
- Existing tiers are collapsing: everyone buys the cheapest, or nobody buys the top.
- Preparing a price change and needing to know which fence moves revenue without killing
  conversion.
- Reviewing "should we add a usage limit?" — the answer depends on the metric, not on taste.

Not for: enterprise contracts with negotiated pricing (this designs self-serve tiers), or
regulated pricing/price-fixing questions. Numbers here are inputs from your own data, not
market research.

## Inputs

- The **value metric**: what unit the customer's value scales with (seats, projects,
  messages, storage, API calls).
- Usage distribution of current customers (percentiles of that metric, not averages).
- Unit cost to serve at those percentiles (so the fence protects margin).
- Willingness-to-pay signals: support requests, churn reasons, what customers ask for.

## Steps

1. **Pick the metric before the tiers.** One primary metric the price scales on, one
   secondary at most. If you cannot name it, pricing will drift into feature-counting.
2. **Choose fences, not feature lists.** A fence is something a customer will not cross
   casually: extra seats, extra project, higher resolution export, audit log retention,
   SSO. Give every tier one uplift per axis, and place the fence where usage data shows the
   customer crosses it (e.g. the 70–85th percentile of self-serve usage).
3. **Write the three-row grid**: entry (for the smallest jobs, deliberately limited),
   middle (the intended majority), top (for the top decile of usage, priced so it converts
   the "just enough" folks upward). Numbers come from the data, not round-room aesthetics.
4. **Run the three checks** before publishing:
   - *Middle wins*: for the median customer, the rate per unit at the middle tier must be
     clearly better than entry, and the top tier must exceed their needs. If the median
     customer fits entry, entry is too generous.
   - *Fence integrity*: each fence must map to a feature customers already ask for; a fence
     nobody mentions is a discount you gave yourself.
   - *Chart test*: plot "usage → price" per tier. The lines must cross (or at least fan out
     sensibly); parallel lines mean the tiers differ only by spirit.
5. **Price the top tier off margin**: top-tier unit cost × target gross margin ≈ its price
   at the fence edge, then add the SSO/audit/admin value. Never let heavy usage pay late.
6. **Decide the legacy path**: existing customers at old prices, grandfather window, or
   forced migration — pick one and write the sentence customers will read.
7. **Set the review trigger**: the metric percentile at which you will re-fence (e.g. "when
   >20% of entry customers hit the usage cap within a month").

## Expected output

```
metric: active projects (self-serve)
entry   $0    3 projects, 1 seat, community support
middle  $29   20 projects, 5 seats, email support, integrations
top     $89   unlimited projects, 20 seats, SSO, audit log (90d), priority support

usage percentiles (current customers): p50 4, p75 11, p90 26, p95 41
fence placement: 3 (entry) sits at p40, 20 (middle) at p88  -> median customer upgrades
chart: price/project at p75 = entry n/a, middle $1.45, top $0.67  -> upward slope, ok
top-tier cost at p95 usage: $14 -> margin 84% at $89
legacy: existing customers keep old price 12 months, no forced migration
review trigger: >20% of entry users hit 3 projects in a month -> raise entry cap or cut
```

## Worked example

A reporting tool priced flat at $49. Usage data shows p50 = 4 projects, p90 = 26. Tiers:
entry $0 / 3 projects (fence at p40 so most teams need 2+ extra), middle $29 / 20 projects
(captures up to p88), top $89 / unlimited + SSO. The chart shows price-per-project falling
as tiers rise, so the middle is cheaper per unit than entry for anyone with more than 3
projects — the intended majority. Top-tier cost at p95 was $14 against $89, so heavy users
fund themselves.

## Failure cases

- **Entry tier too generous** is the most common failure: it is designed to look attractive
  and ends up hosting 70% of users at a cost. Fence entry at a percentile slightly *below*
  the median, not above it.
- **Fences customers do not care about** (e.g. "2 vs 5 colour themes") do not convert;
  they only make the grid look full. Delete them and simplify the tier.
- **Overage billing without a cap** converts one bad month into a churned customer. Either
  offer a hard cap or a soft cap with a warning email, and say which in writing.
- **Grandfathering everything** freezes revenue: a 12-month window with a clear end date,
  not "existing customers keep their price forever".
- **Rounding to psychology numbers** ($29/$89) is fine as a final step; doing it before the
  fence math hides whether the middle tier actually wins.

## Verify

- The usage percentile of each fence is written down, and middle-tier intent matches data.
- Price-per-unit decreases up the ladder (or the exception is documented).
- Top-tier margin at the 95th-percentile usage is positive after unit cost.
- Every fence appears in at least one customer request, support ticket or sales objection.
- The legacy/transition sentence exists and has a date.
