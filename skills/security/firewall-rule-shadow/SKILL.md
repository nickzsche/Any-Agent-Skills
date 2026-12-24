---
name: firewall-rule-shadow
description: Use when auditing a first-match firewall ruleset for rules that can never match.
---

# Firewall Rule Shadow

Finds rules fully covered by an earlier rule with a different action, so they
can never fire. Reads a CSV export and reports the shadowed line and the rule
that hides it. It does not optimise rule order, detect partial overlaps, or
push rules to a device.

## When to use

- Cleaning up a long iptables/security-group/cloud-ACL export before
  shrinking it.
- A `deny` that is not taking effect — check whether an earlier `allow`
  swallows it.
- Pre-change review: will the new rule I am adding actually match anything?

Not for: stateful inspection, NAT rules, application-layer proxies, or
devices with non-first-match evaluation (some cloud ACLs evaluate all rules
and merge).

## Inputs

- `--csv` with header `action,proto,src,dst,port`. `*` means any. `port` is a
  single number or `8000-8080`; `src`/`dst` are CIDRs (`10.0.0.0/8`,
  `2001:db8::/32`) or `*`.
- Optional `--json`.

## Steps

1. Export the rules in evaluation order (top = first evaluated).
2. Map the device's syntax to the CSV columns; keep the order.
3. Run the script. Exit code 1 means at least one shadowed rule was found.
4. Delete or reorder each shadowed rule; re-run until clean.
5. Spot-check that the covering rule's action is what you want for that
   traffic — sometimes the shadow is the bug, sometimes the covered rule is.

## Expected output

Rule count and one line per shadowed rule with its line number, its action,
and the line and action of the rule that covers it.

## Worked example

```bash
$ python3 scripts/rule_shadow.py --csv examples/rules.csv
3 rules checked
line 3 (deny) never matches: shadowed by line 2 (allow)
```

The broad `allow 10.0.0.0/8 → :443` on line 2 matches every packet that the
narrower `deny 10.1.0.0/16 → :443` on line 3 would, so the deny never fires.
To block that subnet it must be moved above the allow.

## Failure cases

- **IPv4 and IPv6 in one ruleset**: rules of different families never cover
  each other; a `0.0.0.0/0` allow does not shadow a `2001:db8::/32` deny.
- **Same-action shadow** is not reported — it is redundancy, not a silent
  failure.
- **Bad CIDR** (`10.0.0.0/33`) raises `ValueError` and the tool exits.
- **Non-first-match platforms** (some cloud security groups) make "shadowed"
  meaningless; do not use this tool on their exports.
- **Port ranges reversed** (`8080-8000`) parse to an empty range and match
  nothing; fix the export.

## Verify

```bash
python3 scripts/rule_shadow.py --self-test
```

Checks subnet and port-range covering, protocol wildcards, IPv6 rules,
mixed-family non-covering, same-action non-reporting, and rejection of a bad
CIDR.
