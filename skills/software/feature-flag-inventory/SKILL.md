---
name: feature-flag-inventory
description: Use when a codebase has accumulated feature flags and nobody knows which are safe to delete. Greps flag reads, classifies them by rollout state, and produces a removal list with the evidence for each decision.
---

# Feature Flag Inventory

Flags are cheap to add and expensive to keep: every stale flag doubles the paths a future
reader has to consider. This skill builds the inventory — every flag read, where it is
evaluated, whether both branches still exist — and ends with a delete list.

## When to use

- A repo has `if (flags.x)` style checks scattered across old and new code.
- A launch finished and the flag is still there months later.
- Onboarding: nobody can tell which flags are load-bearing.
- Before a refactor that touches the flagged code paths.

Not for: deleting flags in production without a rollout check (see Failure cases) or flags
controlled by a vendor SDK you cannot inspect.

## Inputs

- The repository (local checkout).
- The flag provider's naming convention, if it has one (LaunchDarkly, Unleash, env-based,
  DB-backed, hardcoded constants).
- Optional: the list of flags known to be live from the provider dashboard.

## Steps

1. Find every flag read, whatever the API looks like:

   ```bash
   grep -rEn "(flags?\.|FeatureFlag|featureFlag|isEnabled\(|useFlag\(|getFlag\(|FLAG_[A-Z_]+)" \
     --include='*.{py,js,ts,tsx,go,rb,java,kt}' . | grep -v node_modules
   ```

   Collect the names into one list; a flag with zero reads is dead by definition.
2. For each flag, record: name, read locations, provider/definition location, and whether a
   default value is declared in code.
3. Classify with the ladder below, in order — stop at the first match:
   - **DELETE (removed)**: `0` reads of the flag, or every read is inside dead code.
   - **DELETE (launched)**: both branches of the check are still live code, the flag has been
     100% on for longer than one release cycle, and the off-branch has no test asserting it.
   - **KEEP (rollout)**: currently less than 100% rolled out, or the off-branch protects a
     fallback that is documented as needed.
   - **KEEP (kill switch)**: an operational toggle (disable search, disable payments) — these
     are permanently 100% on in happy paths and must not be removed for tidiness.
   - **INVESTIGATE**: reads exist but no definition was found; usually a typo or a
     dynamic name. Do not delete until resolved.
4. For each DELETE, write the removal patch: delete the check *and* the dead branch, remove
   the flag name from the definition/config, and delete tests that only exercised the dead
   branch (and keep the ones that exercised the live branch).
5. Update the provider dashboard (or config file) in the same change so the flag cannot be
   re-enabled into missing code.

## Expected output

```
flag                     reads  state        decision
new_checkout_flow        14     launched     DELETE  (100% on since 2025-08; off-branch untested)
search_v2                 6     rollout 40%  KEEP (rollout)
payments_kill_switch      2     kill switch  KEEP (operational)
enable_telemetry          0     -            DELETE  (dead config key in flags.yaml)
legacy_pricing_path       3     no def found INVESTIGATE (name built dynamically?)
```

Plus, per DELETE, the exact file/line list to remove.

## Worked example

Repo has `flags.yaml` with 12 keys; grep finds reads for 9. `enable_telemetry` has zero
reads → DELETE. `new_checkout_flow` reads in 14 places, dashboard shows 100% since August,
and `tests/checkout_off_test.py` is the only reference to the off-branch → DELETE with the
test. `payments_kill_switch` has one read wrapping the payment call → KEEP, it is an
operational safety net, not rollout debt.

Result: one PR deleting 2 flags and 41 lines of dead branch code.

## Failure cases

- **String-built flag names** (`getFlag("exp_" + variant)`) do not appear in a plain grep.
  Check for concatenation patterns and treat the family as INVESTIGATE.
- **Flags in the database or provider, not code**: a flag with zero code reads may still be
  referenced by copy, analytics or an external service. Removing the dashboard entry is a
  business decision; removing the code read is safe.
- **Deleting a kill switch** because it is "100% on" is the classic mistake. Kill switches
  and rollouts look identical in code; classify by intent, not by value.
- **Off-branch is the error path** (fallback when a service is down): it is not dead even if
  it never runs in tests. Prove it with a test before deleting.
- Flags behind a remote config that isn't in the repo: verify in the provider before removal.

## Verify

- Every flag in the provider/config is in the inventory table (compare counts, not vibes).
- Every DELETE has: zero reads, or a documented launch date plus a reason the off-branch is
  unreachable, and the provider entry removed in the same commit.
- Tests still pass after removal, and no test asserts on a removed flag.
- No KEEP (kill switch) row was derived from launch state alone.
