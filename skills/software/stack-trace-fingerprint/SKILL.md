---
name: stack-trace-fingerprint
description: Use when a log file has many repeated Python tracebacks and you need them grouped by crash site instead of reading each one.
---

# Stack Trace Fingerprint

A production log with 5,000 tracebacks is usually five bugs repeated. This parses
Python traceback blocks, drops file paths and line numbers, and groups them by the
innermost frames plus exception type. You get one line per distinct crash with counts
and percentage share.

## When to use

- Triaging an error log or crash dump from a cron job, worker or API.
- Deciding which bug to fix first by frequency.
- Checking whether a deploy introduced a new crash signature.
- Summarizing a support bundle before pasting it into an issue.
- Comparing two log files after a change (fingerprints should match if nothing broke).

Not for: non-Python stack formats (Java `at ...`, Go panics, JS stacks) — the parser
reads Python `File "...", line N, in func` frames only, and will report no tracebacks
if the format differs.

## Inputs

- A text log file containing one or more Python traceback blocks.
- `--depth N` — how many innermost frames form the signature (default 3; use 1 for
  coarse grouping, 5+ for precise grouping).
- `--top N` — how many groups to print (default 20).

## Steps

1. **Run the fingerprinter** on the log:

   ```bash
   python3 scripts/stack_trace_fingerprint.py crash.log --depth 3
   ```

2. **Read the report** sorted by count:
   - `count` and `%` — share of all tracebacks; the top line is usually the hot bug.
   - `exception` — the exception class of the last line (message ignored for grouping).
   - `[file:func -> ...]` — the innermost frames, basenames only, line numbers dropped.
3. **Tune depth** if the report splits or merges too much:
   - Same handler calling two different failure paths: keep depth 2–3.
   - Identical-looking helper wrappers hiding the real site: raise depth to 4–5.
4. **Investigate the top group** with the original log filtered on its exception.
5. **Re-run after a fix**; the group should shrink or vanish while new groups are absent.

## Expected output

```
   2x  50.0%  TimeoutError  [api.py:get_user -> db.py:load -> pool.py:execute]
   2x  50.0%  ValueError  [worker.py:run_job -> parse.py:parse -> __init__.py:loads]
4 tracebacks in 2 group(s), top 2 shown
```

Exit status: 0 on success (even when no tracebacks are found), 2 on unreadable files
or invalid `--depth`.

## Worked example

`examples/crash.log` has two pool timeouts and two JSON parse errors from a worker:

```bash
$ python3 scripts/stack_trace_fingerprint.py examples/crash.log
   2x  50.0%  TimeoutError  [api.py:get_user -> db.py:load -> pool.py:execute]
   2x  50.0%  ValueError  [worker.py:run_job -> parse.py:parse -> __init__.py:loads]
4 tracebacks in 2 group(s), top 2 shown
```

Both `TimeoutError` rows came from the same innermost frames, so they collapse to one
group even though the timestamps differ. With `--depth 1` both groups reduce to their
innermost frame (`pool.py:execute` and `__init__.py:loads`).

## Failure cases

- **Java/Go/JS stacks** produce `no tracebacks found`. Convert or use the language's
  own grouping tool.
- **Chained exceptions** ("During handling of the above exception..."): each traceback
  is counted separately, so one failure with two blocks counts twice.
- **Multiline source lines** are skipped (indented lines are never treated as the
  exception line), but an exception message spanning lines loses the continuation —
  only the first line's class is kept.
- **Exception class not ending in Error/Exception** (e.g. `StopIteration`) is only
  recognized if written as `StopIteration: ...`; a bare class name still works because
  the parser falls back to the first token.
- **Frames inside `<frozen importlib...>`** use whatever basename Python printed; they
  still group consistently.
- **Very deep recursive stacks** are truncated to `--depth` frames; identical recursion
  levels merge into one group, which is intended.

## Verify

```bash
python3 scripts/stack_trace_fingerprint.py --self-test
```

Asserts grouping of two identical tracebacks plus one distinct one, exception class
extraction, depth truncation, custom exception names, zero-traceback input, and that
the rendered signature contains `pool.py:execute`.
