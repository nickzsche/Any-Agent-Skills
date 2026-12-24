---
name: dependency-upgrade-triage
description: Use when a lockfile bump or a renovate/dependabot PR lists dozens of upgrades and you must decide what is risky without reading every changelog. Ranks upgrades by breakage surface, verifies the lockfile diff, and produces a merge order.
---

# Dependency Upgrade Triage

A PR with 40 version bumps is not one change, it is 40. This skill separates the three that
can break the build from the thirty-seven that cannot, and orders the rest so a failure is
easy to attribute.

## When to use

- Dependabot/Renovate opened a big grouped PR and there is no time to read 40 changelogs.
- A major version bump landed in the lockfile with no code changes in the same PR.
- Deciding whether an upgrade can ship today or needs a dedicated branch.
- After a surprise runtime failure: was it the upgrade you just merged?

Not for: security-driven emergency patching (use the advisory to prioritise, then this to
sequence), or vendored/offline dependency trees you cannot rebuild.

## Inputs

- The lockfile diff (`git diff main -- package-lock.json pnpm-lock.yaml poetry.lock
  requirements.txt go.sum Cargo.lock`) and the manifest diff.
- The runtime/OS constraints (Node 20, Python 3.11, glibc version) if you know them.

## Steps

1. **Extract the change set.** List every package with old → new version. Note *only* the
   semver delta (major/minor/patch) and whether it is a direct or transitive dependency.
2. **Classify each upgrade** into one of four buckets:
   - **T0 runtime/ABI risk** — new *major* of anything the code imports directly, native
     modules (sharp, sqlite3, canvas), or anything pinning the interpreter/runtime.
   - **T1 behaviour risk** — new minor of a library the code calls with non-trivial
     semantics (HTTP clients, date/time, parsers, auth, ORMs). Minor is API-compatible by
     contract, not by behaviour.
   - **T2 build/test risk** — new major of a dev-only tool (linter, test runner, bundler).
     Fails loudly in CI, safe to merge first.
   - **T3 transitive patch** — everything else. Verify the lockfile actually contains it and
     move on.
3. **Check the lockfile diff for surprises**: added/removed transitive packages not implied
   by the manifest change, changed integrity hashes for packages not in the upgrade list, a
   switch of registry or of git/tarball sources. A dependency that changed source is a
   supply-chain question, not a version bump.
4. **Merge order**: T3 + T2 first (should be green in CI), then T1 one at a time, then T0
   in its own branch with the changelog read for the specific APIs this codebase calls.
   Grep for those APIs rather than reading the whole release notes.
5. **Record the plan** in the PR description: bucket per package, merge order, and the
   specific API surfaces you will grep for each T0/T1.
6. **After merging T0/T1**, run the integration path that exercises the library (not just
   unit tests) and check the error rate/latency dashboards for an hour if it is a server
   dependency.

## Expected output

```
bucket  package                 old -> new        action
T0      drizzle-orm            0.28.0 -> 0.31.0   own branch; grep: .select(, .transaction(
T0      better-sqlite3         9.4 -> 11.1        native module; rebuild, check node-gyp
T1      axios                  1.6.2 -> 1.7.4     behaviour: check retry + timeout config
T2      eslint                 8.57 -> 9.0        CI gate; expect config migration
T3      (31 packages)          patch bumps       lockfile verified, no source changes
merge order: T3+T2 → T1 (axios) → T0 (drizzle, better-sqlite3 in separate branches)
```

## Worked example

A grouped PR bumps 34 packages. Triage finds `drizzle-orm` 0.28→0.31 (major, ORM calls in
42 files), `better-sqlite3` 9.4→11.1 (native), `axios` 1.6→1.7 (behaviour), `eslint` 8→9
(dev tool). Lockfile diff contains one unexpected addition: `libsql` pulled in by the new
drizzle — that is a source/architecture change, so the T0 branch is scoped to drizzle+libsql
with an explicit driver decision rather than a silent merge. The remaining 30 patch bumps go
in the same PR as the eslint migration.

## Failure cases

- **Grouped PRs hide a native rebuild**: `better-sqlite3`, `sharp`, `bcrypt` etc. rebuild in
  CI but break a deployment image that lacks build tools. Check the Dockerfile, not just CI.
- **Peer-dependency resolution** can silently change the tree (npm dedupe/overrides). If
  the lockfile shows a package moving *down* a version, stop and read why before merging.
- **Major bumps of a transitive dependency** are invisible in the manifest diff. Sort the
  lockfile diff by package name and check anything with a major delta even if it is indirect.
- **A green CI is not behaviour verification.** Tests do not cover the retry policy you rely
  on; the T1/T0 buckets need the grep-and-read step, which cannot be automated away.
- **Security advisories** sometimes require jumping majors immediately; triage still applies
  but the merge order changes — patch the vulnerable package alone, ship, then tidy.

## Verify

- Every package in the lockfile diff appears in exactly one bucket; the bucket counts add up
  to the diff count.
- No T0 or T1 package is merged in the same commit as a T2 tool migration.
- For each T0/T1, at least one grep line names the API surface checked and the changelog
  section read.
- After merge, the lockfile in the repo equals the lockfile CI installed from (no local
  `npm install` drift).
