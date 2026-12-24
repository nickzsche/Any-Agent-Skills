#!/usr/bin/env python3
"""Explain each OOM kill in a kernel log: which limit was hit, what held the memory, why that victim.

Usage: oom_triage.py [--top N] [--json] KERNEL_LOG      ("-" reads stdin)

Exit: 0 log read (with or without OOM events), 2 unreadable input.
"""
from __future__ import annotations

import argparse
import json
import re
import sys

START = re.compile(r"(\S.{0,14}?) invoked oom-killer:.*?order=(-?\d+)")
KILLED = re.compile(r"Killed process (\d+) \((.*?)\)(?:, UID \d+,)? total-vm:(\d+)kB, anon-rss:(\d+)kB, file-rss:(\d+)kB(?:, shmem-rss:(\d+)kB)?")
CHOSEN = re.compile(r"Kill process (\d+) \((.*?)\) score (\d+) or sacrifice child")
CONSTRAINT = re.compile(r"oom-kill:constraint=(\w+)")
MEMCG = re.compile(r"oom_memcg=([^,\s]+),task_memcg=([^,\s]+)")
HEADER = re.compile(r"\[\s*pid\s*\]\s+(uid\s.*\bname)\s*$")
ROW = re.compile(r"\[\s*(\d+)\]\s+(\d+\s.*\S)")
USAGE = re.compile(r"\b(memory\+swap|memory|swap): usage (\d+)kB, limit (\d+)kB")
STAT = re.compile(r"(?:^|[\s\]])(anon|file|shmem|kernel|kernel_stack|pagetables|percpu|sock|vmalloc|slab|cache|rss) (\d+)\s*$")
STAT_V1 = re.compile(r"\b(cache|rss|shmem):(\d+)KB")
GLOBAL = re.compile(r"\b(active_anon|inactive_anon|active_file|inactive_file|unevictable|slab_reclaimable|slab_unreclaimable|"
                    r"shmem|pagetables|free|free_pcp|free_cma|isolated_anon|isolated_file):(\d+)(?![\dk])")
HUGE = re.compile(r"Node \d+ hugepages_total=(\d+) .*hugepages_size=(\d+)kB")
KSTACK = re.compile(r"^.*Node \d+ active_anon:.*kernel_stack:(\d+)kB")
RAM = re.compile(r"(\d+) pages (RAM|reserved)")
SWAP = re.compile(r"(Free|Total) swap\s*=\s*(\d+)kB")
BUDDY = re.compile(r"Node \d+ \w+: \d+\*(\d+)kB ")


def mib(kb) -> str:
    return f"{kb / 1048576:.1f} GiB" if kb >= 1048576 else f"{kb / 1024:.1f} MiB"


def collect(lines) -> list[dict]:
    events, ev, cols = [], None, None
    for n, raw in enumerate(lines, 1):
        line = raw.rstrip("\r\n")
        m = START.search(line)
        if m:
            ev = {"line": n, "asked": re.split(r"[\]:>] ", m[1])[-1].strip(), "order": int(m[2]), "constraint": None, "oom_memcg": None,
                  "task_memcg": None, "killed": [], "chosen": None, "tasks": [], "usage": {}, "stat": {}, "mem": {}, "huge": 0,
                  "kstack": 0, "ram": {}, "swap": {}, "page_kb": 0, "group": False, "header": False}
            events.append(ev)
            cols = None
            continue
        if ev is None:
            continue
        if m := KILLED.search(line):
            if int(m[1]) not in [k["pid"] for k in ev["killed"]]:     # oom_group logs the first victim twice
                ev["killed"].append({"pid": int(m[1]), "name": m[2], "total_vm": int(m[3]), "anon": int(m[4]), "file": int(m[5]), "shmem": int(m[6] or 0)})
            cols = None
        elif m := CHOSEN.search(line):
            ev["chosen"] = {"pid": int(m[1]), "name": m[2], "score": int(m[3])}
        elif m := HEADER.search(line):
            cols = m[1].split()
            ev["header"] = True
        elif cols and (m := ROW.search(line)):
            # the name is last and may contain spaces
            val = m[2].split(None, len(cols) - 1)
            if len(val) == len(cols) and all(re.fullmatch(r"-?\d+", v) for v in val[:-1]):
                ev["tasks"].append({"pid": int(m[1]), "name": val[-1]} | dict(zip(cols[:-1], map(int, val[:-1]))))
        elif not ev["killed"]:
            if m := CONSTRAINT.search(line):
                ev["constraint"] = m[1].replace("CONSTRAINT_", "")
            if m := MEMCG.search(line):
                ev["oom_memcg"], ev["task_memcg"] = m[1], m[2]
            for k, use, lim in USAGE.findall(line):
                ev["usage"][k] = (int(use), int(lim))
            if m := STAT.search(line):
                ev["stat"].setdefault(m[1], int(m[2]) / 1024)
            if "emory cgroup stats" in line:
                for k, v in STAT_V1.findall(line):
                    ev["stat"][k] = ev["stat"].get(k, 0) + int(v)
            for k, v in GLOBAL.findall(line):
                ev["mem"].setdefault(k, int(v))
            if m := HUGE.search(line):
                ev["huge"] += int(m[1]) * int(m[2])
            if m := KSTACK.search(line):
                ev["kstack"] += int(m[1])
            if m := RAM.search(line):
                ev["ram"][m[2]] = int(m[1])
            if m := SWAP.search(line):
                ev["swap"][m[1]] = int(m[2])
            if not ev["page_kb"] and (m := BUDDY.search(line)):
                ev["page_kb"] = int(m[1])      # the first free-list column is always one page
        if "memory.oom.group set" in line:
            ev["group"] = True
    return events


def explain(ev: dict) -> dict:
    tasks, killed = ev["tasks"], ev["killed"]
    first = killed[0] if killed else None
    row = next((t for t in tasks if first and t["pid"] == first["pid"]), None)
    page = ev["page_kb"]
    if not page and row and row["rss"]:     # a cgroup report has no free lists; use the victim, known in kB and in pages
        page = min((4, 16, 64), key=lambda p: abs(p - sum(first[k] for k in ("anon", "file", "shmem")) / row["rss"]))
    page = page or 4
    cgroup = ev["constraint"] == "MEMCG" or "memory" in ev["usage"]
    limit = ev["usage"].get("memory", (0, 0))[1]
    if cgroup:
        swap = ev["usage"]["memory+swap"][1] - limit if "memory+swap" in ev["usage"] else ev["usage"].get("swap", (0, 0))[1]
        # "9007199254740988kB" means no limit; the kernel then uses the host's swap size, which a cgroup report omits
        total = limit + (swap if 0 < swap < 1 << 50 else 0)
    else:
        total = (ev["ram"].get("RAM", 0) - ev["ram"].get("reserved", 0)) * page + ev["swap"].get("Total", 0)
    # mm/oom_kill.c oom_badness(): rss + swap + page tables, plus oom_score_adj thousandths of the total
    for t in tasks:
        t["swap_kb"] = t.get("swapents", 0) * page
        t["pt_kb"] = t["pgtables_bytes"] // 1024 if "pgtables_bytes" in t else (t.get("nr_ptes", 0) + t.get("nr_pmds", 0)) * page
        t["rss_kb"] = t["rss"] * page
        t["own_kb"] = t["rss_anon"] * page if "rss_anon" in t else t["rss_kb"]
        t["score_kb"] = None if t["oom_score_adj"] == -1000 else t["rss_kb"] + t["swap_kb"] + t["pt_kb"] + t["oom_score_adj"] * total // 1000
    groups: dict[str, dict] = {}
    for t in tasks:
        g = groups.setdefault(t["name"], {"name": t["name"], "count": 0, "own_kb": 0, "swap_kb": 0, "adj": set()})
        g["count"] += 1
        g["own_kb"] += t["own_kb"]
        g["swap_kb"] += t["swap_kb"]
        g["adj"].add(t["oom_score_adj"])
    ranked = sorted(groups.values(), key=lambda g: -(g["own_kb"] + g["swap_kb"]))
    for g in ranked:
        g["adj"] = sorted(g["adj"])

    s, m, use = ev["stat"], ev["mem"], {}
    if cgroup and s:
        shmem = s.get("shmem", 0)
        use = {"process memory (anon)": s.get("anon", s.get("rss", 0)), "tmpfs/shared memory": shmem,
               "file cache": max(0, s.get("file", s.get("cache", 0)) - shmem),
               "kernel": s.get("kernel") or sum(s.get(k, 0) for k in ("kernel_stack", "pagetables", "percpu", "sock", "vmalloc", "slab"))}
        whole = ev["usage"].get("memory", (0, 0))[0]
    elif {"free", "slab_unreclaimable", "active_file"} <= m.keys() and ev["ram"].get("RAM"):
        kb = {k: v * page for k, v in m.items()}
        shmem = kb.get("shmem", 0)
        anon = sum(kb.get(k, 0) for k in ("active_anon", "inactive_anon", "isolated_anon"))
        whole = (ev["ram"]["RAM"] - ev["ram"].get("reserved", 0)) * page
        use = {"process memory (anon)": max(0, anon - shmem), "tmpfs/shared memory": shmem,
               "file cache": sum(kb.get(k, 0) for k in ("active_file", "inactive_file", "isolated_file")),
               "locked (unevictable)": kb.get("unevictable", 0),
               "kernel": kb.get("slab_reclaimable", 0) + kb.get("slab_unreclaimable", 0) + kb.get("pagetables", 0) + ev["kstack"],
               "huge page pool": ev["huge"], "free": kb.get("free", 0) + kb.get("free_pcp", 0)}
        use["not accounted for"] = max(0, whole - sum(use.values()))
    else:
        whole = 0
    use = {k: round(v) for k, v in use.items()}

    notes: list[tuple[str, str]] = []

    def big(key, share=0.2):
        return whole and use.get(key, 0) >= share * whole

    if ev["order"] == -1:
        notes.append(("manual", "order=-1: someone triggered this with SysRq-f, memory was not necessarily short"))
    if cgroup and ev["oom_memcg"] and ev["task_memcg"] and ev["oom_memcg"] != ev["task_memcg"]:
        notes.append(("parent-limit", f"the limit belongs to a parent; the victim lives in {ev['task_memcg']}"))
    if first and ev["asked"] != first["name"][:15]:
        notes.append(("bystander", f"{ev['asked']} asked for the page, {first['name']} was killed for its size; neither has to be the leak"))
    if big("tmpfs/shared memory"):
        seen = max((t.get("rss_shmem", 0) * page for t in tasks), default=0)
        tail = f"; the most any process maps is {mib(seen)}" if any("rss_shmem" in t for t in tasks) else ""
        notes.append(("tmpfs", f"{mib(use['tmpfs/shared memory'])} is tmpfs or shared memory{tail}. Killing a process does not free tmpfs files"))
    if big("kernel"):
        notes.append(("kernel-memory", f"{mib(use['kernel'])} is kernel memory (slab, page tables, stacks); no process row shows it as rss"))
    if big("huge page pool"):
        notes.append(("huge-pages", f"{mib(use['huge page pool'])} is reserved as huge pages and cannot be used for anything else"))
    if big("not accounted for"):
        notes.append(("unaccounted", f"{mib(use['not accounted for'])} is in no counter: drivers, GPU, ZFS ARC, a VM balloon or a kernel leak"))
    if big("free", 0.1) and ev["order"] >= 0:
        why = f"order={ev['order']} needs {2 ** ev['order']} pages in a row" if ev["order"] else "one zone, NUMA node or cpuset ran out, or the log is from a burst"
        if m.get("free_cma", 0) * page * 2 > use["free"]:
            why = f"{mib(m['free_cma'] * page)} of it is CMA, which kernel allocations cannot use"
        notes.append(("not-a-shortage", f"{mib(use['free'])} was free: {why}"))
    if ranked and first and ranked[0]["name"] != first["name"][:15]:
        g = ranked[0]
        notes.append(("bigger-group", f"{g['count']} x {g['name']} hold {mib(g['own_kb'] + g['swap_kb'])} together, more than the victim's name"))
    scored = sorted((t for t in tasks if t["score_kb"] is not None), key=lambda t: -t["score_kb"])
    pick = ev["chosen"]["pid"] if ev["chosen"] else first["pid"] if first else None
    victim = next((t for t in scored if t["pid"] == pick), None)
    rank = victim and 1 + sum(t["score_kb"] > victim["score_kb"] for t in scored)
    if rank and rank > 1:
        notes.append(("skipped", f"{scored[0]['name']} (pid {scored[0]['pid']}) scored higher but was passed over: it was already being killed, or it shares"
                      " memory with an unkillable process"))
    if victim and tasks:
        heavy = max(tasks, key=lambda t: t["rss_kb"] + t["swap_kb"] + t["pt_kb"])
        if heavy["pid"] != pick and heavy["oom_score_adj"] < victim["oom_score_adj"]:
            notes.append(("adj-decided", f"{heavy['name']} (pid {heavy['pid']}) is bigger, but oom_score_adj {heavy['oom_score_adj']}"
                          f" against {victim['oom_score_adj']} moved the kill to {victim['name']}"))
    if ev["chosen"] and first and ev["chosen"]["pid"] != first["pid"]:
        notes.append(("child-killed", f"{ev['chosen']['name']} (pid {ev['chosen']['pid']}) was chosen, but this old kernel kills a child first"))
    if ev["group"] or len(killed) > 1:
        notes.append(("group-kill", f"{len(killed)} processes killed in this event" + (" because memory.oom.group is set" if ev["group"] else "")))
    if ev["swap"].get("Total") and ev["swap"].get("Free", 0) < 0.02 * ev["swap"]["Total"] and not cgroup:
        notes.append(("swap-full", f"all {mib(ev['swap']['Total'])} of swap was used; look at the swap column, not only at rss"))
    if not cgroup and not use:
        notes.append(("no-mem-info", "the Mem-Info block is missing or has lost its indented lines (grep drops them); no memory breakdown"))
    if not tasks:
        notes.append(("no-task-table", "the log has no task table: it is cut, or vm.oom_dump_tasks is 0"))
    if not first:
        notes.append(("no-kill-line", "no 'Killed process' line follows: the log is cut, or nothing could be killed"))
    return {"line": ev["line"], "scope": "cgroup" if cgroup else "host", "constraint": ev["constraint"], "cgroup": ev["oom_memcg"],
            "limit_kb": limit if cgroup else None, "ram_kb": None if cgroup else whole, "page_kb": page, "asked": ev["asked"], "order": ev["order"],
            "killed": killed, "victim_rank": rank, "scored": len(scored), "victim_score_kb": victim and victim["score_kb"],
            "memory_kb": use, "groups": ranked, "notes": [{"rule": r, "message": t} for r, t in notes]}


def show(i: int, e: dict, path: str, top: int) -> None:
    print(f"event {i}  {path}:{e['line']}")
    if e["scope"] == "cgroup":
        print(f"  limit    cgroup {e['cgroup'] or '(path not in log)'}: {mib(e['limit_kb'])}, not the host's RAM")
    else:
        extra = f", constraint {e['constraint']}" if e["constraint"] not in (None, "NONE") else ""
        print(f"  limit    whole host{f': {mib(e['ram_kb'])} RAM' if e['ram_kb'] else ''}{extra}")
    print(f"  asked    {e['asked']}")
    for k in e["killed"][:3]:
        print(f"  killed   {k['name']} (pid {k['pid']}): {mib(k['anon'])} anon, {mib(k['total_vm'])} virtual")
    if e["victim_rank"]:
        print(f"  why      rank {e['victim_rank']} of {e['scored']} by rss + swap + page tables + oom_score_adj")
    if e["memory_kb"]:
        print("  memory   " + ", ".join(f"{k} {mib(v)}" for k, v in sorted(e["memory_kb"].items(), key=lambda x: -x[1]) if v >= 1024))
    if e["groups"]:
        print("  by name    memory       swap  count  adj  process")
    for g in e["groups"][:top]:
        adj = str(g["adj"][0]) if len(g["adj"]) == 1 else "mix"
        print(f"          {mib(g['own_kb']):>10} {mib(g['swap_kb']):>10} {g['count']:6} {adj:>4}  {g['name']}")
    for n in e["notes"]:
        print(f"  - {n['rule']}: {n['message']}")


def self_test() -> int:
    # Hand-made cgroup event. Pages are 4 kB. Hand-computed: big 1000 pages rss + 0 swap + 40 kB tables = 4040 kB,
    # adj 0; small 500 pages = 2000 kB + 40 kB + adj 500/1000 of 10000 kB = 5000 -> 7040 kB, so small dies.
    # shmem 4194304 B = 4096 kB of 10000 kB = 41 %.
    log = """[ 1.000000] web 1 invoked oom-killer: gfp_mask=0xcc0(GFP_KERNEL), order=0, oom_score_adj=0
[ 1.000001] memory: usage 10000kB, limit 10000kB, failcnt 3
[ 1.000001] swap: usage 0kB, limit 0kB, failcnt 0
[ 1.000001] Memory cgroup stats for /a:
[ 1.000001] anon 5120000
[ 1.000001] file 4194304
[ 1.000001] kernel 102400
[ 1.000001] shmem 4194304
[ 1.000002] [  pid  ]   uid  tgid total_vm      rss rss_anon rss_file rss_shmem pgtables_bytes swapents oom_score_adj name
[ 1.000003] [   10]     0    10    90000     1000      900      100         0    40960        0             0 big one
[ 1.000003] docker0: port 1 entered disabled state
[ 1.000003] [   11]     0    11    50000      500      400      100         0    40960        0           500 small
[ 1.000003] [   12]     0    12    50000     2000     2000        0         0    40960        0         -1000 shielded
[ 1.000004] oom-kill:constraint=CONSTRAINT_MEMCG,nodemask=(null),cpuset=/,mems_allowed=0,oom_memcg=/a,task_memcg=/a/b,task=small,pid=11,uid=0
[ 1.000005] Memory cgroup out of memory: Killed process 11 (small) total-vm:200000kB, anon-rss:1600kB, file-rss:400kB, shmem-rss:0kB, UID:0 pgtables:40kB oom_score_adj:500
"""
    (ev,) = collect(log.splitlines())
    e = explain(ev)
    assert e["asked"] == "web 1" and e["scope"] == "cgroup" and e["limit_kb"] == 10000, e
    assert (e["victim_rank"], e["scored"], e["victim_score_kb"]) == (1, 2, 7040), e
    assert [g["name"] for g in e["groups"]] == ["shielded", "big one", "small"] and e["groups"][1]["own_kb"] == 3600
    assert e["memory_kb"] == {"process memory (anon)": 5000, "tmpfs/shared memory": 4096, "file cache": 0, "kernel": 100}
    assert {n["rule"] for n in e["notes"]} == {"parent-limit", "bystander", "tmpfs", "bigger-group", "adj-decided"}, e["notes"]
    # same victim on a 64 kB page kernel: 500 pages are 32000 kB
    (e64,) = map(explain, collect(log.replace("anon-rss:1600kB, file-rss:400kB", "anon-rss:25600kB, file-rss:6400kB").splitlines()))
    assert e64["page_kb"] == 64 and e64["groups"][-1]["own_kb"] == 25600
    # host event, old kernel: nr_ptes is in pages; the parent is chosen, its child dies.
    # 1000 RAM - 100 reserved = 900 pages = 3600 kB. Counters: 100+50 anon - 10 shmem = 140, file 30, slab 20, free 200,
    # shmem 10 pages -> 400; 900 - 400 = 500 pages = 2000 kB in no counter.
    old = """Dec 24 05:07:02 h kernel: job invoked oom-killer: gfp_mask=0x201da, order=2, oom_score_adj=0
Mem-Info:
active_anon:100 inactive_anon:50 isolated_anon:0
 active_file:10 inactive_file:20 isolated_file:0
 slab_reclaimable:5 slab_unreclaimable:15
 mapped:9 shmem:10 pagetables:0 bounce:0
 free:200 free_pcp:0 free_cma:0
Node 0 active_anon:400kB inactive_anon:200kB shmem:40kB free:9kB
Node 0 DMA: 1*4kB (U) 0*8kB = 4kB
Free swap  = 0kB
Total swap = 1000kB
1000 pages RAM
100 pages reserved
[ pid ]   uid  tgid total_vm      rss nr_ptes nr_pmds swapents oom_score_adj name
[   20]     0    20     9000      100       3       1       50             0 job
[   21]     0    21     9000       10       3       1        0             0 kid
Out of memory: Kill process 20 (job) score 134 or sacrifice child
Killed process 21 (kid), UID 0, total-vm:36000kB, anon-rss:40kB, file-rss:0kB, shmem-rss:0kB
"""
    (o,) = map(explain, collect(old.splitlines()))
    # rss 400 + swap 200 + tables 16 = 616 kB; of 3600 + 1000 kB = 133.9 thousandths, the kernel's "score 134"
    assert o["victim_rank"] == 1 and o["victim_score_kb"] == 616 and o["ram_kb"] == 3600, o
    assert o["memory_kb"]["not accounted for"] == 2000 and o["memory_kb"]["process memory (anon)"] == 560, o["memory_kb"]
    assert {n["rule"] for n in o["notes"]} == {"bystander", "unaccounted", "not-a-shortage", "bigger-group", "child-killed", "swap-full"}, o["notes"]
    # malformed: cut after the first line, no event, bytes that are not text
    (cut,) = map(explain, collect(log.splitlines()[:1]))
    assert {n["rule"] for n in cut["notes"]} == {"no-mem-info", "no-task-table", "no-kill-line"}
    assert collect(["nothing here", "\udcff\x00", ""]) == []
    print("self-test ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("log", nargs="?", metavar="KERNEL_LOG", help='"-" for stdin')
    ap.add_argument("--top", type=int, default=5, help="process names to show per event (default 5)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if not a.log:
        ap.error("give a kernel log")
    try:
        if a.log == "-":
            sys.stdin.reconfigure(errors="surrogateescape")
            events = collect(sys.stdin)
        else:
            with open(a.log, encoding="utf-8", errors="surrogateescape") as fh:
                events = collect(fh)
    except OSError as exc:
        print(f"error: {a.log}: {exc.strerror}", file=sys.stderr)
        return 2
    done = [explain(e) for e in events]
    if a.json:
        print(json.dumps(done, indent=2))
        return 0
    for i, e in enumerate(done, 1):
        show(i, e, a.log, a.top)
    tally: dict[str, int] = {}
    for e in done:
        for k in e["killed"]:
            tally[k["name"]] = tally.get(k["name"], 0) + 1
    print(f"{len(done)} OOM events" + (", killed: " + ", ".join(f"{k} x{v}" for k, v in sorted(tally.items(), key=lambda x: -x[1])) if tally else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
