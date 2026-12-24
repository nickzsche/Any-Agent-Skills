#!/usr/bin/env python3
"""Find flaky tests by comparing JUnit XML reports from repeated runs.

Usage:
  python3 flaky_tests.py run1.xml run2.xml run3.xml
  python3 flaky_tests.py --fail-on-flaky reports/*.xml --json
  python3 flaky_tests.py --self-test
"""
from __future__ import annotations

import argparse
import json
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path


def parse_report(path: Path) -> list[tuple[str, str, str]]:
    """Return [(suite, name, status)] where status is pass|fail|skip."""
    tree = ET.parse(path)
    out = []
    for case in tree.iter("testcase"):
        name = case.get("name", "?")
        suite = case.get("classname") or case.get("file") or ""
        if case.find("failure") is not None or case.find("error") is not None:
            status = "fail"
        elif case.find("skipped") is not None:
            status = "skip"
        else:
            status = "pass"
        out.append((suite, name, status))
    return out


def classify(reports: list[Path]) -> dict[str, list[dict]]:
    seen: dict[tuple[str, str], dict[str, int]] = defaultdict(
        lambda: {"pass": 0, "fail": 0, "skip": 0, "runs": 0})
    for path in reports:
        for suite, name, status in parse_report(path):
            rec = seen[(suite, name)]
            rec[status] += 1
            rec["runs"] += 1
    groups: dict[str, list[dict]] = {"flaky": [], "always_failing": [], "stable": []}
    for (suite, name), rec in sorted(seen.items()):
        item = {"id": f"{suite}::{name}" if suite else name, **rec}
        if rec["pass"] > 0 and rec["fail"] > 0:
            groups["flaky"].append(item)
        elif rec["fail"] > 0:
            groups["always_failing"].append(item)
        else:
            groups["stable"].append(item)
    for g in groups.values():
        g.sort(key=lambda x: (-x["fail"], x["id"]))
    return groups


def render(groups: dict[str, list[dict]], file_count: int) -> str:
    lines = [f"JUnit reports scanned: {file_count}"]
    for key, label in (("flaky", "flaky"), ("always_failing", "always failing"),
                       ("stable", "stable")):
        items = groups[key]
        lines.append(f"{label} ({len(items)})")
        for it in items:
            detail = f"{it['fail']} fail / {it['pass']} pass / {it['skip']} skip in {it['runs']} runs"
            lines.append(f"  {it['id']}  [{detail}]")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("reports", nargs="*", type=Path)
    ap.add_argument("--fail-on-flaky", action="store_true",
                    help="exit 1 when at least one test both passed and failed")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    if args.self_test:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            xml_tpl = """<testsuites><testsuite name="s">
  <testcase classname="t" name="stable"/>
  <testcase classname="t" name="flaky">{flaky}</testcase>
  <testcase classname="t" name="broken"><failure message="boom"/></testcase>
  <testcase classname="t" name="skipped"><skipped/></testcase>
</testsuite></testsuites>"""
            paths = []
            for i, bad in enumerate([False, True, False]):
                p = d / f"run{i}.xml"
                p.write_text(xml_tpl.format(flaky="<failure/>" if bad else ""),
                             encoding="utf-8")
                paths.append(p)
            g = classify(paths)
            assert [x["id"] for x in g["flaky"]] == ["t::flaky"], g["flaky"]
            assert g["flaky"][0]["fail"] == 1 and g["flaky"][0]["pass"] == 2
            assert [x["id"] for x in g["always_failing"]] == ["t::broken"]
            ids = {x["id"] for x in g["stable"]}
            assert ids == {"t::stable", "t::skipped"}
            import contextlib
            import io
            with contextlib.redirect_stdout(io.StringIO()):
                assert main([str(p) for p in paths] + ["--fail-on-flaky", "--json"]) == 1
            # single run: nothing can be flaky
            assert classify([paths[0]])["flaky"] == []
        print("self-test ok")
        return 0

    if not args.reports:
        print("error: pass at least one JUnit XML report", file=sys.stderr)
        return 2
    missing = [str(p) for p in args.reports if not p.is_file()]
    if missing:
        print(f"error: missing reports: {', '.join(missing)}", file=sys.stderr)
        return 2
    try:
        groups = classify(args.reports)
    except ET.ParseError as exc:
        print(f"error: bad XML: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(groups, indent=2))
    else:
        print(render(groups, len(args.reports)))
    if args.fail_on_flaky and groups["flaky"]:
        return 1
    return 0


def _file_error(e: OSError, out=None) -> int:
    """One line `error: <file>: <reason>`; return exit code 2."""
    import sys
    print(f"error: {getattr(e, 'filename', None) or e}: {e.strerror or e}",
          file=out if out is not None else sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except OSError as e:
        raise SystemExit(_file_error(e))
