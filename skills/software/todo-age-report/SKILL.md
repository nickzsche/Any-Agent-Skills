---
name: todo-age-report
description: Use when a git repo's TODO and FIXME comments need ages from blame to find stale debt.
---

# TODO Age Report

Scans git-tracked text files for `TODO`, `FIXME`, `HACK`, and `XXX` markers,
blames each line to get its last-touching author and date, and flags markers
older than a threshold. It uses the last commit that touched the line, which
can be newer than the comment's true origin after reformatting or file moves.

## When to use

- Grooming a backlog: which TODO comments have sat for months.
- Pre-release hygiene: list debt older than a quarter for triage.
- Checking a codebase after a reorg: "everyone said they'd fix this in 2024".
- Reporting stale markers per file/author to a team.

Not for: GitHub issue tracking, multiline block comments (only the marker line
is captured), or measuring when the code was originally written (blame reports
the last edit, not creation).

## Inputs

- `--root` path inside a git repository (default: current directory).
- `--older-than` days threshold (default 90).
- Optional `--json`.

## Steps

1. Run inside the repo root or point `--root` at it.
2. Review `todos` (count) and `stale` (count older than the threshold).
3. Each line shows file:line, marker, age in days, author, and the comment text
   (truncated to 80 chars).
4. Sort order is oldest first, so the top of the list is the worst debt.
5. Triage: delete obsolete TODOs, convert real ones into issues, and use
   `--json` to feed a report.
6. Exit code 1 when stale markers exist — wire into a non-blocking CI report.

## Expected output

Header with root and threshold, `todos` and `stale` counts, then one indented
line per marker (`!` marks stale). `--json` returns a `todos` array with
`file`, `line`, `marker`, `text`, `author`, `date`, `age_days`, `stale`.

## Worked example

Create a scratch repo from `examples/sample_repo/` and commit it with a fixed
past date, then run the report:

```bash
$ mkdir /tmp/todo-demo && cp examples/sample_repo/*.py /tmp/todo-demo/
$ cd /tmp/todo-demo && git init -q . && git add . && \
  GIT_AUTHOR_NAME=Demo GIT_AUTHOR_EMAIL=d@example.com \
  GIT_AUTHOR_DATE=2026-01-05T10:00:00Z GIT_COMMITTER_DATE=2026-01-05T10:00:00Z \
  git commit -qm initial
$ python3 /path/to/scripts/todo_age.py --root /tmp/todo-demo --older-than 30
TODO age report: /tmp/todo-demo (stale > 30d)
todos   2
stale   2
  ! legacy.py:2 [TODO]   353d Demo: remove the CSV fallback once the new exporter ships
  ! report.py:2 [FIXME]   353d Demo: totals are off when a month has 31 days
```

Both markers are far older than 30 days, so both are stale. (Ages are days
between the commit date and the day you run the command; 353 is what it printed
when last run on 2026-12-24.)

## Failure cases

- **Not a git repo**: exits 2 with `not a git repo or git failed`. Run from
  inside the work tree or pass `--root`.
- **Untracked files** are invisible (the scan uses `git ls-files`); add them or
  inspect separately.
- **Uncommitted lines**: blame reports the working-tree commit for lines not yet
  committed — commit before measuring age.
- **Reformatting resets age**: blame attributes the line to whoever ran the
  formatter, undercounting old debt.
- **Markers inside strings or docs** are still matched; the regex is textual,
  not language-aware. Word boundaries avoid `TODOLIST` but not `"TODO"` strings.
- **Submodules/vendored dirs** are skipped (`node_modules`, `vendor`, `dist`,
  `build`, `.git`).

## Verify

```bash
python3 scripts/todo_age.py --self-test
```

The self-test builds a temp git repo with one committed `# TODO` line dated 2020,
then asserts one finding at line 1, marker `TODO`, author `Test`, age > 365 days,
and `stale` true.
