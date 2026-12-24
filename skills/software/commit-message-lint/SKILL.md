---
name: commit-message-lint
description: Use when commit messages need checking against length, imperative mood, and WIP rules.
---

# Commit Message Lint

Checks a batch of commit messages for the mechanical conventions most review
guides enforce: subject length, imperative mood, no trailing period, blank line
before the body, body line length, and leftover `WIP`/`fixup!`/`squash!`
markers. It does not judge whether the message describes the change well.

## When to use

- Reviewing a branch's commit history before opening a pull request.
- Enforcing a commit convention in a repo with no commitlint/hook installed.
- Cleaning a squash candidate list so the final message reads well.
- Pre-commit or CI check on the last commit message.

Not for: Conventional Commits type validation (use semver-bump-suggest instead),
sign-off/DCO trailers, or checking whether the diff matches the message.

## Inputs

- A text file of commit messages, separated by a line containing only `---`.
  Get one with:
  `git log --format='%B%n---' main..HEAD > messages.txt`
- Or `-` to read from stdin.

## Steps

1. Dump the commits you want to check into `messages.txt` as above.
2. Run `python3 scripts/lint_commits.py messages.txt`.
3. Fix each reported issue: shorten the subject, rewrite past tense
   ("added", "fixed", "updates") as an imperative ("add", "fix", "update"),
   drop the trailing period, insert a blank line before the body.
4. Re-run until it prints `0 with issues`. Exit code is 0 only when clean.

## Expected output

One block per commit: `commit N: ok (<subject>)` or `commit N: <subject>`
followed by indented `- <issue>` lines, then a summary line
`N commits, M with issues`.

## Worked example

`examples/commits.txt` (git log style, three messages) with this skill's script:

```bash
$ python3 scripts/lint_commits.py examples/commits.txt
commit 1: ok (Add export button to report page)
commit 2: fixes the login redirect.
  - subject ends with a period
  - subject uses 'fixes' instead of imperative mood
commit 3: feat: added retry to webhook delivery
  - subject uses 'added' instead of imperative mood

3 commits, 2 with issues
```

Commit 1 passes (imperative, 36 chars, body wrapped under 72). Commit 2 fails on
two rules; commit 3 fails the imperative check because the type prefix is
allowed but "added" is past tense.

## Failure cases

- **Subject length counts characters, not graphemes** — an emoji or combining
  mark can push a visually short subject over 72.
- **Conventional prefixes are tolerated**: `feat: added x` is still flagged for
  "added"; `feat: add x` passes.
- **WIP detection is prefix-only** — `WIP` later in the subject is ignored.
- **Merge and revert commits** (`Merge branch ...`, `Revert "..."`) are checked
  like any other; add an ignore rule at your hook layer if noisy.
- **Multi-line subjects** (a wrapped first paragraph with no blank line) are
  reported as "line 2 must be blank before the body" rather than joined.
- A message with no body line is fine; a second line that is not blank is not.

## Verify

```bash
python3 scripts/lint_commits.py --self-test
```

Runs assertions on one clean message and seven bad patterns (period, past tense,
WIP prefix, missing blank line, long subject, long body line, empty message),
plus the `---` block parser. Prints `self-test ok` when all pass.
