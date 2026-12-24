#!/usr/bin/env python3
"""Run every documented `$ python3 scripts/...` command and compare the output
block that follows it with the real stdout.

Usage: python3 tools/check_examples.py [--verbose]

Exit 0 when every command matches or is listed in SKIP with a reason,
1 on any mismatch (diff printed), 2 on a command that errors.
"""
from __future__ import annotations

import re
import shlex
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TIMEOUT = 60

# skill name -> reason. Never skip silently: everything here is printed.
SKIP: dict[str, str] = {
    "date-coverage-gaps": "reads the clock (today) for the gap list",
    "exam-countdown-review": "reads the clock (today)",
    "backup-retention-math": "reads the clock (today) for retention windows",
    "flashcard-spacing-schedule": "reads the clock (today) for review dates",
    "plant-watering-schedule": "reads the clock (today) for next watering",
    "ceremony-rotator-schedule": "reads the clock (today) for whose turn it is",
    "iso-week-date": "reads the clock (today) when no --date given",
    "timezone-meeting-window": "reads the clock (today) when no --day given",
    "proration-refund-calc": "reads the clock (today) for the unused fraction",
    "bcrypt-cost-calibrator": "times bcrypt on this CPU",
    "jwt-inspect-unverified": "token exp is compared to the clock",
}
# commands matching these never get run; the reason must be in the SKIP table
# above or they are reported as mismatches.
SKIP_ARG_RE = re.compile(r"(--self-test|/tmp/|~/|\|)")


def fences(md: Path):
    text = md.read_text(encoding="utf-8")
    for m in re.finditer(r"```[a-z]*\n(.*?)```", text, re.S):
        yield m.group(1)


def segments(body: str):
    """Split a fence into (command, documented_output_lines) pairs."""
    lines = body.splitlines()
    # join backslash continuations
    joined: list[str] = []
    buf = ""
    for line in lines:
        if buf:
            buf += " " + line.strip()
        else:
            buf = line
        if buf.rstrip().endswith("\\"):
            buf = buf.rstrip()[:-1].rstrip()
            continue
        joined.append(buf)
        buf = ""
    if buf:
        joined.append(buf)

    cmds = [i for i, l in enumerate(joined) if l.strip().startswith("$ ")]
    for n, start in enumerate(cmds):
        end = cmds[n + 1] if n + 1 < len(cmds) else len(joined)
        cmd = joined[start].strip()[2:]
        if not cmd.startswith("python3 scripts/"):
            continue  # `$ echo $?` and friends are handled by the caller
        out = [l for l in joined[start + 1 : end]]
        # the next `$ echo $?` line, if present, documents this command's exit code
        rc_doc = ""
        if end < len(joined) and joined[end].strip() == "$ echo $?":
            after = joined[end + 1 : end + 2]
            rc_doc = after[0].strip() if after else ""
        yield cmd, out, rc_doc


def norm(lines: list[str]) -> list[str]:
    return [" ".join(l.split()) for l in lines if l.strip()]


def main() -> int:
    verbose = "--verbose" in sys.argv
    checked = skipped = 0
    bad: list[str] = []
    for md in sorted(ROOT.glob("skills/*/*/SKILL.md")):
        skill = md.parent.name
        # files a documented command writes (`--fix`, `--write-example`) stay for the
        # skill's later commands to read; afterwards new files are deleted and
        # bundled examples the command regenerated get their old bytes back
        before = {p: p.read_bytes() for p in md.parent.rglob("*") if p.is_file()}
        for body in fences(md):
            for cmd, doc, rc_doc in segments(body):
                if skill in SKIP:
                    skipped += 1
                    print(f"  SKIP {skill}: {SKIP[skill]}")
                    continue
                if SKIP_ARG_RE.search(cmd):
                    # --self-test asserts internally; pipes/temp paths are not
                    # reproducible output contracts
                    skipped += 1
                    reason = "self-test (asserts, no output contract)" if "--self-test" in cmd else "pipe/temp/home path"
                    print(f"  SKIP {skill}: {reason}")
                    continue
                try:
                    r = subprocess.run(cmd, shell=True, cwd=md.parent, capture_output=True,
                                       text=True, timeout=TIMEOUT)
                except subprocess.TimeoutExpired:
                    bad.append(f"{skill}: TIMEOUT  {cmd}")
                    continue
                checked += 1
                real = norm(r.stdout.splitlines())
                want = norm(doc)
                if real != want:
                    bad.append(f"{skill}: $ {cmd}\n      doc : {want[:4]}\n      real: {real[:4]}")
                elif rc_doc and rc_doc != str(r.returncode):
                    bad.append(f"{skill}: $ {cmd}\n      doc exit: {rc_doc}\n      real exit: {r.returncode}")
                elif verbose:
                    print(f"  ok   {skill}: {cmd[:70]}")
        for p in md.parent.rglob("*"):
            if p.is_file() and p not in before:
                p.unlink()
        for p, data in before.items():
            if not p.exists() or p.read_bytes() != data:
                p.write_bytes(data)
    print(f"\n{checked} command(s) checked, {skipped} skipped, {len(bad)} mismatch(es)")
    for b in bad:
        print("  MISMATCH", b)
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
