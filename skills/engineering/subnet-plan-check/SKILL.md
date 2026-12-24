---
name: subnet-plan-check
description: Use when an IP address plan exists as a spreadsheet and you must catch overlapping subnets before deploying it. Parses a CIDR list, detects overlaps and duplicates, and prints usable host counts per range.
---

# Subnet Plan Check

Overlapping subnets are the failure that looks fine on paper and breaks routing three weeks
later. This validates an address plan mechanically: every range parsed, overlaps and
duplicates named, usable host counts shown.

## When to use

- A VPC / VLAN / site address plan is a table of CIDRs and someone is about to implement it.
- You merged two networks and need to know where they collide.
- Reviewing a plan for wasted space (a /29 for two hosts, a /16 for a lab).
- Before adding a new subnet: check what it would overlap.

Not for: firewall rule review, route table computation, IPv6 planning with many prefixes
(the script handles v6 arithmetic but the host-count wording is IPv4-oriented), or NAT
translation checks.

## Inputs

- CSV with `name,cidr` (extra columns such as `vlan`, `site` are kept in the report).
- Optional: `--allow-overlap` to report but exit 0 (for plans that intentionally use the
  same range in isolated environments).

## Steps

1. Export the plan to CSV and run:

   ```bash
   python3 scripts/subnet_plan.py plan.csv
   ```

2. Fix every `OVERLAP` row. Two ranges overlap when either contains the other or they share
   any address — check `contains` direction, since `/24 inside two /26s` only overlaps if the
   `/24` is a superset of both.
3. Renumber the later-planned subnet, not the one already deployed. Then re-run.
4. Review the `usable` column: a subnet with fewer than 4 usable addresses for a segment
   that will need a gateway, a switch and at least one server is a design mistake.
5. Only after the run exits 0, implement.

## Expected output

```
name          cidr            usable  first          last            vlan
office-lan    10.0.1.0/24      254     10.0.1.1       10.0.1.254      10
office-voice  10.0.1.128/25    126     10.0.1.129     10.0.1.254      20
lab           10.0.2.0/24      254     10.0.2.1       10.0.2.254      30

CONFLICTS
  OVERLAP  office-lan 10.0.1.0/24 and office-voice 10.0.1.128/25
  DUPLICATE  lab and lab-b ("10.0.2.0/24")
3 subnets, 634 usable addresses, 2 conflicts
```

Exit code 0 when the plan is clean, 1 when conflicts exist, 2 on a parse error.

## Worked example

`examples/plan.csv` mixes a `/24` with a `/25` carved out of the same block plus a duplicate
entry:

```bash
$ python3 scripts/subnet_plan.py examples/plan.csv
name          cidr                usable  first            last             extra
office-lan    10.0.1.0/24            254  10.0.1.1         10.0.1.254       vlan=10
office-voice  10.0.1.128/25          126  10.0.1.129       10.0.1.254       vlan=20
lab           10.0.2.0/24            254  10.0.2.1         10.0.2.254       vlan=30
lab-b         10.0.2.0/24            254  10.0.2.1         10.0.2.254       vlan=30

CONFLICTS
  OVERLAP    office-lan 10.0.1.0/24 and office-voice 10.0.1.128/25
  DUPLICATE  lab 10.0.2.0/24 and lab-b 10.0.2.0/24
4 subnets, 888 usable addresses, 2 conflicts
```

Fix: move `office-voice` to `10.0.3.0/25` and drop the duplicate row → clean plan, exit 0.

## Failure cases

- **Same range in genuinely separate environments** (staging overriding prod ranges): use
  `--allow-overlap` and document why in the plan, rather than deleting the check.
- **`/31` point-to-point links** have 2 usable addresses (RFC 3021) and `/32` host routes have
  1; the usable column reports 0 for both in IPv4 convention — treat those rows as
  "no broadcast domain needed" and verify by intent, not by the number.
- **IPv6** magnitudes are huge and printed as such; a `/64` is the correct answer for a
  segment, not a `/48` carved per host. The overlap check is still valid.
- **Non-CIDR entries** (`10.0.1.1-10.0.1.50`, hostnames) fail parsing with the row number.
  Convert them to CIDRs first; do not let the script guess.
- **A missing CSV column** (`cidr` absent) exits 2 rather than silently checking nothing.

## Verify

```bash
python3 scripts/subnet_plan.py --self-test
```

Asserts the sample plan reports exactly the two conflicts, that usable counts are 254/126
for /24 and /25, that a clean plan exits 0, and that a malformed CIDR exits 2.
