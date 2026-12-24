---
name: changelog-from-commits
description: Use when a release needs user-facing changelog notes from conventional commit subjects. Groups feat/fix/perf/docs into markdown sections and pulls breaking changes into their own section.
---

# Changelog From Commits

Release notes written from memory omit the fix that broke someone and list internal
chores users don't care about. This parses conventional commit subjects
(`type(scope)!: summary`), groups them into Breaking Changes / Features / Fixes /
Performance / Refactoring / Documentation, and skips chore/test/ci by default.

## When to use

- Tagging a release and needing `CHANGELOG.md` entries from `git log`.
- Converting squash-merge titles into user-facing notes.
- Backfilling release notes for past versions from the commit history.
- Reviewing whether a release contains breaking changes before publishing.

Not for: commit messages that are not conventional (`fixed bug`, merge commits) —
those are skipped silently, so run it on a clean history or squash first; also not for
generating marketing announcements.

## Inputs

- A text file with one commit subject per line (strip hashes with
  `git log v1.3.0..HEAD --pretty=%s > commits.txt`).
- Optional `--version 1.4.0`, `--date YYYY-MM-DD` (default today).
- `--include-all` to put chores/tests/other conventional types into an Other section.

Recognized types and sections: `feat` → Features, `fix` → Fixes, `perf` →
Performance, `refactor` → Refactoring, `docs` → Documentation. Any type with `!` before
the colon goes to Breaking Changes (and only there).

## Steps

1. **Export commit subjects** for the range you are releasing:

   ```bash
   git log v1.3.0..HEAD --pretty=%s > commits.txt
   ```

2. **Generate the section**:

   ```bash
   python3 scripts/changelog_from_commits.py commits.txt --version 1.4.0 --date 2027-01-10
   ```

3. **Edit the summary lines for users**: replace internal phrasing ("refactor store",
   "bump deps") with the visible effect, and add an upgrade note under each Breaking
   Change describing what to change.
4. **Drop noise**: lines that don't matter to users (`chore`, `test`, `ci` are already
   skipped; delete any internal-only features by hand).
5. **Prepend the generated `## <version> - <date>` block** to `CHANGELOG.md` (newest
   first) and commit it with the release tag.

## Expected output

```
# Changelog

## 1.4.0 - 2027-01-10

### Breaking Changes
- **api:** drop v1 endpoints

### Features
- **search:** add phrase filter

### Fixes
- **upload:** handle empty file

### Performance
- cache user lookups

### Documentation
- update install steps
```

## Worked example

`examples/commits.txt` contains a breaking feat, a normal feat, a fix, a perf commit,
a docs commit and a chore:

```bash
$ python3 scripts/changelog_from_commits.py examples/commits.txt --version 1.4.0 --date 2027-01-10
# Changelog

## 1.4.0 - 2027-01-10

### Breaking Changes
- **api:** drop v1 endpoints

### Features
- **search:** add phrase filter

### Fixes
- **upload:** handle empty file

### Performance
- cache user lookups

### Documentation
- update install steps
```

The `chore(deps): bump requests` line is omitted; with `--include-all` it lands under
`### Other`.

## Failure cases

- **Non-conventional subjects are skipped** (`Fix crash on empty file` without a
  colon). They don't error; if the output looks sparse, check the input format or
  squash-merge with conventional titles.
- **Merge commits** (`Merge branch 'x'`) are ignored; exclude them with
  `--no-merges` or use squash merges.
- **Breaking commas inside a scope or summary** are preserved fine; multi-line commit
  bodies are not read — a `BREAKING CHANGE:` footer in the body is missed unless the
  subject has `!`. Check the full commit bodies for breaking footers when in doubt.
- **Duplicate entries**: cherry-picks or reverts show up as separate lines; delete
  them in the edit pass.
- **No conventional commits at all** exits 2 with a message rather than writing an
  empty changelog; export a different range.
- **Type casing**: `Feat:` is matched case-insensitively; unknown types like `security:`
  only appear with `--include-all`, so rename them to `fix:` when they are fixes.

## Verify

```bash
python3 scripts/changelog_from_commits.py --self-test
```

Asserts parsing of scope and `!`, breaking entries appear only under Breaking Changes,
features/fixes/perf/docs land in their sections, chores are omitted by default and
included under Other with `--include-all`, and the version/date heading is emitted.
