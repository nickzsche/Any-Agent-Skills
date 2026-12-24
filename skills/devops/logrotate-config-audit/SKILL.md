---
name: logrotate-config-audit
description: Use when a log keeps growing although logrotate is configured, rotated files have names like app.log.1.gz.1.gz, log lines vanish after rotation, or a new logrotate drop-in needs a review before it ships.
---

# Logrotate Config Audit

Reads logrotate config the way logrotate does (main file, then drop-ins, with global options
carried along) and reports entries that are skipped, never fire or lose lines. logrotate
mostly prints such problems to a journal nobody reads and carries on with the other logs:

- **A comment after a value disables the entry.** `rotate 14 # two weeks` is "bad rotation
  count" and the whole entry is skipped. `weekly # x` also drops every entry below it.
- **`size` and `daily` do not combine.** The one written last wins.
- **Two entries for the same file:** the first one read wins. The second is cut off at the
  shared file, so files sorted after it are not rotated either.
- **`app.log*` matches `app.log.1.gz`,** so rotated files are rotated again and never expire.
- **A global option in a drop-in leaks** into every drop-in that sorts after it.

## When to use

- A disk filled up with a log that has a logrotate entry.
- `logrotate.service` is failed, or `/var/log` holds oddly named copies.
- Review of a new `/etc/logrotate.d/` file in a pull request or package.

Not for: estimating how much disk the logs need (`log-volume-forecast`), journald limits
(`SystemMaxUse`), or container logs written by the Docker `json-file` driver.

## Inputs

- The **main** config, usually `/etc/logrotate.conf`. It follows `include`. A drop-in checked
  alone lacks the global defaults, so `no-rotate-count` may be a false alarm there.
- `--root DIR` when `/etc` was copied elsewhere: it is put in front of absolute includes.
- `--runs hourly` if logrotate itself is started every hour. The default is `daily`, as in the
  stock `logrotate.timer`.
- `--json` for machine output.

## Steps

1. Find out how often logrotate starts: `systemctl cat logrotate.timer`, or look for
   `/etc/cron.hourly/logrotate`. Pass that as `--runs`.

2. Run the audit from this folder:

   ```bash
   python3 scripts/logrotate_audit.py /etc/logrotate.conf
   ```

3. Fix `high` findings first:

   | Rule | Fix |
   |---|---|
   | `bad-value` | Put comments on their own line. Units are `k`, `M`, `G`; `1m`, `1MB` and `1.5M` are refused |
   | `criterion-override` | `daily` + `maxsize 100M` rotates on either condition, `daily` + `minsize` needs both |
   | `duplicate-entry` | Merge the entries. `ignoreduplicates` helps only in the entry that is read **first** |
   | `rotates-own-output` | Use a glob that ends in the real extension (`*.log`), or `olddir` |
   | `no-rotate-count` | Set `rotate N`; the default 0 deletes the log at rotation |
   | `missing-endscript` | Put `endscript` on its own line |
   | `runs-too-rarely` | `hourly` needs an hourly timer; change `logrotate.timer` too |
   | `dateext-collision` | Add `dateformat -%Y%m%d-%s` |
   | `include-unreadable` | Correct the path, or pass `--root` |

4. For each `writer-not-told`, find out how the program writes. If it opens the file for every
   line, or is a short job such as `apt`, nothing is wrong. If it keeps the file open, add a
   `postrotate` that makes it reopen the log. Use `copytruncate` only when it cannot reopen:
   lines written between the copy and the truncation are lost.

5. Check what the text cannot show: `stat -c '%a %U %n' /etc/logrotate.d/*`. logrotate(8)
   requires that config files are not writable by group or others.

6. Let logrotate confirm, without changing any file:

   ```bash
   logrotate -d /etc/logrotate.conf 2>&1 | grep -E 'error|overrides'
   ```

## Expected output

`FILE:LINE [severity] rule: message` per finding, then the number of entries and findings.
Exit code 1 if there is a high finding, 0 if not, 2 if a config given on the command line cannot
be read.

## Worked example

`examples/etc/` is a small copied `/etc` with three drop-ins:

```bash
$ python3 scripts/logrotate_audit.py --root examples examples/etc/logrotate.conf
examples/etc/logrotate.d/api:2 [medium] writer-not-told: no postrotate and no copytruncate: a program that keeps the log open goes on writing to the renamed file; compress without delaycompress then deletes that file, and those lines with it
examples/etc/logrotate.d/api:4 [high] criterion-override: 'daily' cancels 'size' from line 3; the last one wins, they do not combine (minsize = time AND size, maxsize = time OR size)
examples/etc/logrotate.d/api:5 [high] bad-value: rotate '14    # two weeks': a comment must be on its own line; the whole entry is skipped
examples/etc/logrotate.d/nginx:1 [medium] global-leak: 'compress' is outside any { } in a drop-in; it changes the defaults of every entry read after it, other files included
examples/etc/logrotate.d/nginx:2 [low] script-per-file: postrotate runs once per rotated file; add sharedscripts to signal the program once
examples/etc/logrotate.d/nginx:2 [low] size-checked-daily: size limits are tested only when logrotate runs (once a day); the log can grow far past them in between
examples/etc/logrotate.d/shop:1 [high] duplicate-entry: /var/log/nginx/shop.log overlaps /var/log/nginx/*.log (examples/etc/logrotate.d/nginx:2); the first entry read wins, and this one stops at the shared file
examples/etc/logrotate.d/shop:1 [high] runs-too-rarely: hourly, but logrotate itself runs once a day; change logrotate.timer or cron too
examples/etc/logrotate.d/shop:6 [high] rotates-own-output: /var/log/shop/worker.log* also matches the rotated file worker.log-20250101.gz; it is rotated again on every run and never expires
examples/etc/logrotate.d/shop:6 [low] size-checked-daily: size limits are tested only when logrotate runs (once a day); the log can grow far past them in between
4 entries, 5 high, 2 medium, 3 low
$ echo $?
1
```

How to read it:

- **api** - the entry is skipped because of `# two weeks`, so `access.log` grows for ever. After
  that is fixed, the log rotates daily whatever its size, since `daily` comes after `size 100M`.
  The file says the API never reopens its log, so it also needs `copytruncate`.
- **nginx** - works, but its `compress` on line 1 also compresses the logs in `shop`, which is
  why the predicted name there ends in `.gz`.
- **shop** - `shop.log` already belongs to the nginx entry, so `hourly` and `rotate 48` never
  apply to it. `worker.log*` rotates its own archives.

logrotate 3.21.0 on the same files, with the paths moved to a scratch directory (`logrotate -d`,
filtered as in step 6, directory shortened to `...`):

```text
note: 'daily' overrides previously specified 'size'
error: api:5 bad rotation count '14    # two weeks'
error: found error in .../srv/api/log/access.log , skipping
error: found error in file api, skipping
error: shop:1 duplicate log entry for .../var/log/nginx/shop.log
error: found error in file shop, skipping
```

It does not mention the self-matching glob, the leaked `compress`, the hourly entry under a daily
timer or the program that never reopens its log. Those are the reason to run the audit as well.

## Failure cases

- **`logrotate -d` says "log does not need rotating" and you conclude the entry is broken.** A
  log missing from the state file counts as rotated today. Test with
  `logrotate -v -f -s /tmp/state FILE` on a **copy** of the logs; `-f` really rotates.
- **"found error in file X, skipping" reads as if all of X is dropped.** After a bad `rotate` or a
  duplicate, the other entries still work. After a bad `weekly` or a missing `endscript`, the
  entries below are lost. The message of each finding says which case applies.
- **Overlap between two globs is missed.** `/v/a*.log` and `/v/*b.log` both match `/v/ab.log`, but
  the tool only compares a pattern with another pattern's text and never looks at the disk. Look
  for `duplicate log entry` in step 6.
- **`tabooext` and `taboopat` are not applied.** Only the built-in ignored endings (`.dpkg-old`,
  `.rpmsave`, `~` and so on) are. Discard findings in files your own list excludes.
- **After the fix the log still grows.** The program is still writing to the renamed or deleted
  file. `lsof +L1` lists open deleted files; reload the program once to release the space.

## Verify

```bash
$ python3 scripts/logrotate_audit.py --self-test
self-test ok
```

The expected results in the self-test were observed on logrotate 3.21.0 with small scratch logs, or
are quoted from logrotate(8). After a fix, the audit must report `0 high`, and after the next
timer run `grep YOURLOG /var/lib/logrotate/status` must show the new date.
