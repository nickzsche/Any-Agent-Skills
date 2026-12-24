---
name: oom-killer-log-triage
description: Use when a process was "Killed", a container shows OOMKilled or exit code 137, or a kernel log has "invoked oom-killer", and you must find what used the memory and which limit was hit.
---

# OOM Killer Log Triage

Reads the OOM reports in a kernel log and says, for each kill, which limit was hit, what held the
memory, and why that process died. These points are easy to get wrong by eye:

- **The table is in pages, the `Killed process` line is in kB.** `rss 8240` is 32 MiB on a 4 kB page
  kernel and 515 MiB on a 64 kB one (some arm64 and ppc64 systems).
- **`invoked oom-killer` names the process that asked for one page.** It is often not the victim, and
  neither has to be the leak. The kernel kills the biggest score, not the fastest grower.
- **`total-vm` is address space, not memory.** Go and Java processes show many GiB of it.
- **`Memory cgroup out of memory` is a container or service limit.** The host can have free RAM, so
  adding host RAM fixes nothing.
- **tmpfs files (`/dev/shm`, `emptyDir` with `medium: Memory`) are in no process row.** They count
  against the cgroup, and they stay when a process is killed.
- **`rss` leaves out swap.** The leaking process can have a small `rss` and all of its memory in
  `swapents`.

## When to use

- Exit code 137, `OOMKilled`, or a service that disappears without a message of its own.
- "The database was killed, does it leak?"
- The same service is killed again after its limit was raised.

Not for: finding the leak inside a process (use a heap profiler), kills by `systemd-oomd` or
`earlyoom` (they write their own message, not `invoked oom-killer`), or Java `OutOfMemoryError`.

## Inputs

- The kernel log with **full lines**, from `journalctl -k`, `dmesg`, `/var/log/kern.log` or `-` for
  stdin. Do not filter it with `grep`: the memory counters are on lines with no keyword.
- `--top N` process names per event (default 5). `--json` for machine output.

## Steps

1. Get the log of the boot in which it happened. On Kubernetes this is the node's log, not the pod's.

   ```bash
   journalctl -k -b --no-pager > kernel.log       # -b -1 for the boot before
   ```

2. Run the triage:

   ```bash
   python3 scripts/oom_triage.py kernel.log
   ```

3. Read `limit` first. `cgroup` means a limit somebody set, `whole host` means RAM plus swap ran out.
4. Read `memory`, and act on the largest part:

   | Largest part | Next step |
   |---|---|
   | process memory | The top of `by name`. Compare several events: the name that grows is the suspect |
   | tmpfs/shared memory | `df -h -t tmpfs` and `du -xsh /dev/shm`, also inside the container; `ipcs -m` |
   | kernel | `slabtop -o -s c`; many processes or connections also cost page tables and sockets |
   | huge page pool | `sysctl vm.nr_hugepages`, often left from an old database setup |
   | not accounted for | GPU, drivers, ZFS ARC (`/proc/spl/kstat/zfs/arcstats`), VM balloon |
   | free | Not a shortage. The note names the reason: `order`, CMA, or a zone or cpuset |

5. Read `by name`. Several workers of one name add up, although each is small. `adj` shows who was
   protected (-1000 is never killed) or offered first.
6. Choose the fix, and say which one it is: stop the growth, limit the grower in its own cgroup, clean
   or cap the tmpfs, use fewer workers, or raise the limit when the use is legitimate. Lowering
   `oom_score_adj` of the victim only changes who dies next.

## Expected output

One block per event with the log line, then a total per killed name. Exit code 0 if the log was read,
also with 0 events, and 2 if the file cannot be read.

## Worked example

`examples/kernel.log` is a real OOM on Linux 6.17, made in a systemd service with `MemoryMax=110M`.
Names and paths were changed and the stack trace and zero counters removed. The team's question was
"postgres was killed, does postgres leak?"

```bash
$ python3 scripts/oom_triage.py examples/kernel.log
event 1  examples/kernel.log:1
  limit    cgroup /system.slice/shop.service: 110.0 MiB, not the host's RAM
  asked    report-job
  killed   postgres (pid 3816778): 28.1 MiB anon, 44.9 MiB virtual
  why      rank 1 of 6 by rss + swap + page tables + oom_score_adj
  memory   process memory (anon) 65.0 MiB, tmpfs/shared memory 44.0 MiB
  by name    memory       swap  count  adj  process
            28.1 MiB    0.0 MiB      1  200  postgres
            27.2 MiB    0.0 MiB      3  200  shop-worker
            25.8 MiB    0.0 MiB      1  200  report-job
             6.0 MiB    0.0 MiB      1  200  shop-master
  - bystander: report-job asked for the page, postgres was killed for its size; neither has to be the leak
  - tmpfs: 44.0 MiB is tmpfs or shared memory; the most any process maps is 0.0 MiB. Killing a process does not free tmpfs files
event 2  examples/kernel.log:27
  limit    cgroup /system.slice/shop.service: 110.0 MiB, not the host's RAM
  asked    report-job
  killed   report-job (pid 3816782): 49.6 MiB anon, 66.9 MiB virtual
  why      rank 1 of 5 by rss + swap + page tables + oom_score_adj
  memory   process memory (anon) 65.1 MiB, tmpfs/shared memory 44.0 MiB
  by name    memory       swap  count  adj  process
            49.6 MiB    0.0 MiB      1  200  report-job
            27.2 MiB    0.0 MiB      3  200  shop-worker
             6.0 MiB    0.0 MiB      1  200  shop-master
  - tmpfs: 44.0 MiB is tmpfs or shared memory; the most any process maps is 0.0 MiB. Killing a process does not free tmpfs files
2 OOM events, killed: postgres x1, report-job x1
```

How to read it:

- **Postgres did not leak.** It was the biggest process by a small margin when `report-job` asked for
  a page.
- **`report-job` is the grower:** 25.8 MiB in event 1 and 49.6 MiB in event 2, in the same second,
  after the kill had made room for it.
- **40 % of the limit is a file in tmpfs.** No process maps it, so the task table does not show it.
- Fix: run `report-job` in its own unit with its own limit, and clean `/dev/shm`. Protecting postgres
  with `OOMScoreAdjust` would have killed a worker or the job, and kept the shortage.

## Failure cases

- **`0 OOM events`, but the process was killed.** The log is from another boot (`-b -1`), the ring buffer
  of `dmesg` has dropped it, or something else sent SIGKILL. Exit code 137 only means signal 9.
  Look for `systemd-oomd`, `earlyoom`, or a stop timeout.
- **`no-mem-info` or `no-task-table`.** The log was filtered or cut. Take it again without `grep`. If the
  table is missing in the full log, `sysctl vm.oom_dump_tasks` is 0.
- **The log is newest first** (web interfaces of routers and log services). The tables come before their
  header and are not read. Turn the file around: `tac kernel.log | python3 scripts/oom_triage.py -`.
- **`skipped`: a higher score was not killed.** That process usually was the victim of an earlier event
  and has not exited yet. Look at the events before it.
- **The sum of `by name` is higher than the RAM.** Kernels before 6.8 have no `rss_anon` column, so
  the tool shows `rss`, which counts shared pages once per process. Compare with `memory`.
- **The log has the short name only.** The kernel keeps 15 characters. Match the pid with the
  service's own log, or use `task_memcg` in the `oom-kill:` line.

## Verify

```bash
$ python3 scripts/oom_triage.py --self-test
self-test ok
```

The kernel's own decision is the check: `why` must say `rank 1`. In 54 kernel logs from public GitHub
issues (kernels 3.2 to 7.1), the computed score put the kernel's victim first in 60 of the 64 events with
a complete task table. The other 4 are `skipped` cases. After the fix, the kill counter must stop rising
under the same load: `grep oom_kill /sys/fs/cgroup/<path>/memory.events`.
