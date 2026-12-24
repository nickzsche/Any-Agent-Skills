#!/usr/bin/env python3
"""Rank the nodes of a PostgreSQL EXPLAIN (ANALYZE, FORMAT JSON) plan by their own time.

Usage:
  psql -XqAt -f query.sql > plan.json     # query starts with EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)
  python3 pg_explain.py plan.json [--top 5] [--json]
  python3 pg_explain.py --self-test

EXPLAIN prints time and rows as averages per loop, and a node's time includes its
children. Here: total = time * loops / processes, self = total - children.
Exit 0 with a report, 2 on bad input.
"""
from __future__ import annotations

import argparse
import json
import sys

OFF = 10          # flag row estimates wrong by this factor or more
MIN_SHARE = 0.10  # give advice only for nodes that take at least this share of the time
# nodes that read all their input even when a LIMIT above them stops early
BLOCKING = {"Sort", "Aggregate", "Hash", "Materialize", "WindowAgg", "Incremental Sort"}


def label(n: dict) -> str:
    parts = [n["Node Type"]]
    if n.get("Index Name"):
        parts.append(f"using {n['Index Name']}")
    if n.get("Relation Name"):
        alias = n.get("Alias", n["Relation Name"])
        parts.append(f"on {n['Relation Name']}" + (f" {alias}" if alias != n["Relation Name"] else ""))
    if n.get("CTE Name"):
        parts.append(f"on {n['CTE Name']}")
    return " ".join(parts)


def flatten(root: dict) -> list[dict]:
    """One row per node, parents first. Times are milliseconds of elapsed time."""
    rows: list[dict] = []
    cte: dict[str, float] = {}  # CTE name -> time not yet charged to a CTE Scan

    def walk(n: dict, depth: int, procs: int, stops_early: bool) -> dict:
        loops = n["Actual Loops"]
        row = {"node": n, "label": label(n), "depth": depth, "loops": loops,
               "total": n["Actual Total Time"] * loops / procs,
               "est": n["Plan Rows"], "act": n["Actual Rows"], "stops_early": stops_early}
        rows.append(row)
        # below Gather the loops of the leader and all workers are added up, but they overlap in time
        inner_procs = procs * (n.get("Workers Launched", 0) + 1) if n["Node Type"].startswith("Gather") else procs
        spent = 0.0
        kids = []
        # CTEs first: their readers below need the time
        for c in sorted(n.get("Plans", []), key=lambda c: not c.get("Subplan Name", "").startswith("CTE ")):
            early = n["Node Type"] == "Limit" or (stops_early and n["Node Type"] not in BLOCKING)
            if c.get("Parent Relationship") == "Inner" and (
                    n.get("Join Type") in ("Semi", "Anti") or n.get("Inner Unique")):
                early = True
            k = walk(c, depth + 1, inner_procs, early)
            name = c.get("Subplan Name", "")
            if name.startswith("CTE "):
                cte[name[4:]] = k["total"]  # runs inside the CTE Scan that reads it, not here
            else:
                spent += k["total"]
                kids.append(k)
        own = row["total"] - spent
        if n["Node Type"] == "CTE Scan":
            used = min(own, cte.get(n.get("CTE Name", ""), 0.0))
            cte[n.get("CTE Name", "")] = cte.get(n.get("CTE Name", ""), 0.0) - used
            own -= used
        row["self"] = max(own, 0.0)
        row["off"] = misestimate(row)
        # blame the deepest wrong node: errors above it are inherited
        row["origin"] = row["off"] is not None and not any(k["off"] or k.get("inherits") for k in kids)
        row["inherits"] = bool(row["off"]) or any(k["off"] or k.get("inherits") for k in kids)
        return row

    walk(root, 0, 1, False)
    return rows


def misestimate(row: dict) -> float | None:
    est, act = max(row["est"], 1), max(row["act"], 1)
    if row["loops"] == 0 or (row["stops_early"] and act < est):
        return None  # never ran, or was stopped before it could return every row
    ratio = max(est / act, act / est)
    return ratio if ratio >= OFF else None


def findings(plan: dict, rows: list[dict]) -> list[str]:
    execution = plan.get("Execution Time") or rows[0]["total"]
    out = []
    for r in rows:
        n, loops = r["node"], r["loops"]
        if r["origin"]:
            way = "under" if r["act"] > r["est"] else "over"
            out.append(f"{r['label']}: rows {way}estimated {r['off']:.0f}x (planned {r['est']}, got {r['act']:.10g} "
                       "per loop); join choices above it rest on this")
        if n.get("Sort Space Type") == "Disk":
            out.append(f"{r['label']}: sort spilled {n['Sort Space Used']} kB to disk, work_mem is too small")
        if n.get("Hash Batches", 1) > 1 or n.get("HashAgg Batches", 1) > 1:
            out.append(f"{r['label']}: hash split into {max(n.get('Hash Batches', 1), n.get('HashAgg Batches', 1))}"
                       " batches on disk, work_mem is too small")
        if r["self"] < MIN_SHARE * execution:
            continue
        removed, kept = n.get("Rows Removed by Filter", 0) * loops, r["act"] * loops
        if removed >= 9 * max(kept, 1):
            out.append(f"{r['label']}: read {removed + kept:.0f} rows to keep {kept:.0f}, "
                       f"no index covers {n.get('Filter')}")
        if n.get("Heap Fetches", 0) > kept / 10 and n["Node Type"] == "Index Only Scan":
            out.append(f"{r['label']}: {n['Heap Fetches']} heap fetches in an index-only scan, VACUUM the table")
        if n.get("Lossy Heap Blocks"):
            out.append(f"{r['label']}: bitmap is lossy ({n['Lossy Heap Blocks']} blocks), work_mem is too small")
        if loops >= 1000:
            out.append(f"{r['label']}: {loops} loops of {n['Actual Total Time']:g} ms each; "
                       "reduce the loops, the single step is fast")
    for t in plan.get("Triggers", []):
        if t["Time"] >= MIN_SHARE * execution:
            out.append(f"trigger {t.get('Constraint Name') or t['Trigger Name']}: {t['Time']:.1f} ms in "
                       f"{t['Calls']} calls, not part of any plan node (foreign key without an index?)")
    jit = plan.get("JIT", {}).get("Timing", {}).get("Total", 0)
    if jit >= MIN_SHARE * execution:
        out.append(f"JIT compilation took {jit:.1f} ms, compare with SET jit = off")
    if plan.get("Planning Time", 0) > execution:
        out.append("planning took longer than execution")
    return out


def load(text: str) -> dict:
    try:
        data = json.loads(text)
    except ValueError:
        raise ValueError("not JSON; use EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) and psql -XqAt") from None
    plan = data[0] if isinstance(data, list) and data else data
    if not isinstance(plan, dict) or "Plan" not in plan:
        raise ValueError("no \"Plan\" key; this is not EXPLAIN output")
    if "Actual Total Time" not in plan["Plan"]:
        raise ValueError("no actual times; run EXPLAIN with ANALYZE and without TIMING OFF")
    return plan


def report(plan: dict, top: int) -> str:
    rows = flatten(plan["Plan"])
    execution = plan.get("Execution Time") or rows[0]["total"]
    out = [f"execution {execution:.1f} ms, planning {plan.get('Planning Time', 0):.1f} ms, {len(rows)} nodes",
           f"{'SELF ms':>9} {'SHARE':>6} {'TOTAL ms':>9} {'LOOPS':>7} {'PLANNED':>9} {'ACTUAL':>9}  NODE"]
    for r in sorted(rows, key=lambda r: -r["self"])[:top]:
        out.append(f"{r['self']:>9.1f} {r['self'] / execution if execution else 0:>6.0%} {r['total']:>9.1f} "
                   f"{r['loops']:>7} {r['est']:>9} {r['act']:>9.10g}  {r['label']}")
    found = findings(plan, rows)
    out.append(f"findings: {len(found)}")
    return "\n".join(out + [f"  - {f}" for f in found])


def self_test() -> int:
    import io
    assert _file_error(FileNotFoundError(2, "No such file or directory", "x"), out=io.StringIO()) == 2

    def node(kind, ms, loops=1, est=1, act=1, plans=(), **kw):
        return {"Node Type": kind, "Actual Total Time": ms, "Actual Loops": loops,
                "Plan Rows": est, "Actual Rows": act, "Plans": list(plans), **kw}

    def by(rows):
        return {r["label"]: r for r in rows}

    # Hand computed: inner 0.02 ms * 4000 loops = 80; join 100 - 80 - 15 = 5; scan 15.
    # By printed time the scan (15) looks 750 times worse than the index scan (0.02).
    scan = node("Seq Scan", 15, est=10, act=4000, **{"Relation Name": "a", "Rows Removed by Filter": 96000, "Filter": "(x = 1)"})
    inner = node("Index Scan", 0.02, 4000, **{"Relation Name": "b", "Index Name": "b_i", "Parent Relationship": "Inner"})
    plan = {"Plan": node("Nested Loop", 100, est=10, act=4000, plans=[scan, inner]), "Execution Time": 101}
    r = by(flatten(plan["Plan"]))
    got = [round(r[k]["self"], 6) for k in ("Nested Loop", "Seq Scan on a", "Index Scan using b_i on b")]
    assert got == [5, 15, 80], got
    # the join inherits the scan's 400x error; only the scan is blamed
    assert r["Seq Scan on a"]["origin"] and not r["Nested Loop"]["origin"]
    text = " | ".join(findings(plan, flatten(plan["Plan"])))
    assert "underestimated 400x" in text and "read 100000 rows to keep 4000" in text and "4000 loops" in text, text

    # 2 workers + leader: 3 loops of 40 ms overlap, so elapsed is 40, not 120
    g = node("Gather", 50, plans=[node("Seq Scan", 40, 3, **{"Relation Name": "a"})], **{"Workers Launched": 2})
    r = by(flatten(g))
    assert (r["Seq Scan on a"]["total"], r["Gather"]["self"]) == (40, 10), r

    # CTE time (30) belongs to the CTE Scan (32 -> 2), and is not subtracted from the join above
    c = node("Hash Join", 40, plans=[
        node("CTE Scan", 32, **{"CTE Name": "w", "Parent Relationship": "Outer"}),
        node("Sort", 30, **{"Subplan Name": "CTE w", "Parent Relationship": "InitPlan"})])
    r = by(flatten(c))
    assert [r[k]["self"] for k in ("Hash Join", "CTE Scan on w", "Sort")] == [8, 2, 30], r

    # LIMIT stops the scan early: 10 of 100000 rows is not a wrong estimate, but below a Sort it is
    lim = node("Limit", 1, act=10, est=10, plans=[node("Seq Scan", 1, est=100000, act=10)])
    assert not any(x["off"] for x in flatten(lim))
    lim = node("Limit", 1, act=10, est=10, plans=[node("Sort", 1, est=100000, act=10, plans=[node("Seq Scan", 1, est=100000, act=10)])])
    assert [x["off"] for x in flatten(lim)] == [None, None, 10000]
    # never executed: loops 0
    assert flatten(node("Seq Scan", 0, 0, est=5000, act=0))[0]["off"] is None

    t = {"Plan": node("ModifyTable", 5), "Execution Time": 905,
         "Triggers": [{"Trigger Name": "RI_x", "Constraint Name": "fk_o", "Time": 900, "Calls": 10}]}
    assert findings(t, flatten(t["Plan"]))[0].startswith("trigger fk_o: 900.0 ms in 10 calls")

    for bad, why in (("Seq Scan on a (cost=0..1)", "not JSON"), ("[]", "Plan"),
                     ('[{"Plan": {"Node Type": "Result"}}]', "ANALYZE")):
        try:
            load(bad)
            raise AssertionError(f"accepted {bad}")
        except ValueError as e:
            assert why in str(e), e
    print("self-test ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("plan", nargs="?", help="EXPLAIN JSON file, or - for stdin")
    ap.add_argument("--top", type=int, default=5)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if not a.plan:
        ap.error("plan file is required (- for stdin)")
    if a.plan == "-":
        text = sys.stdin.read()
    else:
        with open(a.plan, encoding="utf-8") as f:
            text = f.read()
    try:
        plan = load(text)
    except ValueError as e:
        print(f"error: {a.plan}: {e}", file=sys.stderr)
        return 2
    if a.json:
        rows = flatten(plan["Plan"])
        keys = ("label", "depth", "self", "total", "loops", "est", "act")
        print(json.dumps({"nodes": [{k: r[k] for k in keys} for r in rows], "findings": findings(plan, rows)}, indent=2))
    else:
        print(report(plan, a.top))
    return 0


def _file_error(e: OSError, out=None) -> int:
    """One line `error: <file>: <reason>`; return exit code 2."""
    print(f"error: {getattr(e, 'filename', None) or e}: {e.strerror or e}",
          file=out if out is not None else sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except OSError as e:
        raise SystemExit(_file_error(e))
