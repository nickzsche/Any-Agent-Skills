---
name: semver-bump-suggest
description: Use when deciding the next semantic version from conventional commits since a tag.
---

# Semver Bump Suggest

Reads the commit subjects since the last release and recommends the next
semantic version: major if any commit is breaking (`!` or `BREAKING CHANGE:`),
minor if any is `feat:`, otherwise patch. It assumes Conventional Commits
syntax and does not look at the diff — a breaking change without a marker is
classified as whatever its type says.

## When to use

- Cutting a release and picking `1.4.2` → `1.5.0` vs `2.0.0`.
- Reviewing whether a branch has accidentally picked up a breaking marker.
- Writing a release script that bumps `package.json`/`pyproject.toml`.
- Checking that commit prefixes follow the convention at all.

Not for: generating changelogs (use changelog-from-commits), deciding if a
change is *semantically* breaking without commit markers, or pre-1.0 special
rules (it bumps 0.x like any x.y.z; decide policy yourself).

## Inputs

- One commit subject per line (or full `git log --format=%s` output) in a file
  or stdin via `-`.
- `--current X.Y.Z` (optional; leading `v` allowed) to print the suggested
  next version. Without it the script prints just the bump level.

## Steps

1. List the commits in the release range:
   `git log v1.4.2..HEAD --format=%s > commits.txt`
2. Run `python3 scripts/semver_bump.py commits.txt --current 1.4.2`.
3. Check the `bump` line: `major`, `minor`, or `patch`. If it looks wrong,
   inspect the counts — a `feat!:` or a `BREAKING CHANGE:` footer in any commit
   forces major.
4. Apply the suggested version to your manifest and tag it.
5. If there are zero commits, the script prints `no commits` and exits 0; do
   not cut a release from an empty range.

## Expected output

A small table: commit count, breaking count, feature count, other count, the
bump level, and (with `--current`) the current and suggested versions.

## Worked example

`examples/commits.txt` has one feature, one fix, one chore and one docs commit:

```bash
$ python3 scripts/semver_bump.py examples/commits.txt --current 1.4.2
commits          4
breaking         0
features         1
other            3
bump             minor
current          1.4.2
suggested        1.5.0
```

Add `feat!: drop legacy auth` to the file and the same command prints
`breaking 1`, `bump major`, `suggested 2.0.0`.

## Failure cases

- **Squash merges lose the markers**: if the merged PR title is `feat: ...`
  but one inside commit was breaking, the range shows only the squash subject
  unless `BREAKING CHANGE:` is in the body — this script reads subjects only,
  so it will suggest minor. Check the diff yourself for breaking changes.
- **Footer-only breaking markers** are detected: `BREAKING CHANGE:` anywhere
  in the text counts, so `git log --format=%B` works too.
- **Non-conventional subjects** (`Merge branch`, `Revert ...`, `wip`) count as
  `other` and never trigger minor/major; a range of only those suggests patch.
- **Leading `v` on --current** is stripped, but `1.4.2-rc.1` prerelease strings
  fail with `not a semver x.y.z`.
- **Case**: prefixes must be lowercase; `Feat:` is `other`.

## Verify

```bash
python3 scripts/semver_bump.py --self-test
```

Asserts the classification for feature-only, feature+fix, fix+chore, `!`,
`BREAKING CHANGE:` footer, and docs-only ranges, plus `next_version` for major,
minor, patch, a leading `v`, and rejection of a malformed `1.4`.
