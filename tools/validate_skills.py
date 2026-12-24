#!/usr/bin/env python3
"""Validate every SKILL.md in this repo.

Usage: python3 tools/validate_skills.py [--json]

Checks:
  - files live at skills/<category>/<skill-name>/SKILL.md
  - YAML frontmatter has non-empty `name` and `description`
  - `name` equals the folder name; lowercase, hyphenated
  - description starts with "Use when" (self-contained trigger)
  - every scripts/<file> and examples/<file> mentioned in SKILL.md exists
  - no obvious secrets
  - every scripts/*.py takes a missing file without a traceback: one line
    `error: <file>: <reason>` (or argparse usage) and exit 2
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ROOT / "skills"
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
# scripts whose positional argument is not a file path (probed with a path they'd accept)
PROBE_ARGS = {"css-specificity-score": ["--list", "/nonexistent/z.csv"]}  # file is a flag, not positional
NOT_A_FILE_PROBE = {
    "dns-mail-audit": "positional = domain name (network lookup)",
    "frame-budget-breakdown": "positional = name=ms formula entries",
    "regex-backtracking-check": "positional = regex patterns",
    "office-metadata-scrubber/scripts/make_example.py": "generator, takes no input",
}
SECRET_RE = re.compile(
    r"(ghp_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY)"
)


def parse_frontmatter(text: str) -> dict[str, str] | None:
    if not text.startswith("---\n"):
        return None
    end = text.find("\n---", 4)
    if end == -1:
        return None
    block = text[4:end]
    out: dict[str, str] = {}
    key = None
    for line in block.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line.startswith("  ") and key:  # folded continuation
            out[key] += " " + line.strip()
            continue
        if ":" not in line:
            return None
        key, value = line.split(":", 1)
        key = key.strip()
        out[key] = value.strip().strip(">|").strip()
    return out


def check_skill(md: Path) -> list[str]:
    errs: list[str] = []
    rel = md.relative_to(ROOT)
    parts = md.parts
    if len(parts) < 4 or parts[-1] != "SKILL.md":
        errs.append(f"{rel}: unexpected path")
    folder = md.parent.name
    category = md.parent.parent.name
    if category == "skills":
        errs.append(f"{rel}: skill must sit in skills/<category>/<skill>/")
    if not NAME_RE.match(folder):
        errs.append(f"{rel}: folder name not lowercase-hyphenated: {folder}")

    text = md.read_text(encoding="utf-8")
    fm = parse_frontmatter(text)
    if fm is None:
        return errs + [f"{rel}: missing or unparseable frontmatter"]
    if not fm.get("name"):
        errs.append(f"{rel}: frontmatter missing name")
    elif fm["name"] != folder:
        errs.append(f"{rel}: name '{fm['name']}' != folder '{folder}'")
    desc = fm.get("description", "")
    if not desc:
        errs.append(f"{rel}: frontmatter missing description")
    elif not desc.startswith("Use when"):
        errs.append(f"{rel}: description must start with 'Use when'")

    body = text[text.find("\n---", 4) + 4:]  # everything after the frontmatter block
    for required in ("When to use", "Steps", "Worked example", "Failure", "Verify"):
        if required.lower() not in body.lower():
            errs.append(f"{rel}: body missing section matching '{required}'")

    # skip globs and files a documented command writes (`wrote examples/x`)
    refs = set(re.findall(r"(?:scripts|examples)/[\w.\-/]+", text))
    refs = {r for r in refs if "*" not in r and re.search(r"\.\w+$", r)
            and f"wrote {r}" not in text}
    for ref in refs:
        if not (md.parent / ref).exists():
            errs.append(f"{rel}: referenced {ref} does not exist")

    if SECRET_RE.search(text):
        errs.append(f"{rel}: looks like it contains a secret")
    for script in (md.parent / "scripts").glob("*"):
        if not script.is_file() or script.suffix != ".py":
            continue
        if SECRET_RE.search(script.read_text(encoding="utf-8", errors="ignore")):
            errs.append(f"{script.relative_to(ROOT)}: looks like it contains a secret")
        skill = md.parent.name
        key = skill if skill in NOT_A_FILE_PROBE else f"{skill}/scripts/{script.name}"
        if key in NOT_A_FILE_PROBE:
            print(f"  SKIP {script.relative_to(ROOT)}: {NOT_A_FILE_PROBE[key]}")
            continue
        r = subprocess.run([sys.executable, script.name, *PROBE_ARGS.get(skill, ["/nonexistent/z.csv"])],
                           cwd=script.parent, capture_output=True, text=True, timeout=30)
        out = r.stderr + r.stdout
        last = out.strip().splitlines()[-1] if out.strip() else "no output"
        # argparse usage for a non-file positional/flag is a valid rejection (rc 2, no traceback)
        if r.returncode != 2 or "Traceback" in out:
            errs.append(f"{script.relative_to(ROOT)}: missing file -> rc={r.returncode}, {last}")
        elif "usage:" not in out and not out.strip().startswith("error: "):
            errs.append(f"{script.relative_to(ROOT)}: missing file -> not one error line: {last}")
    return errs


def main() -> int:
    files = sorted(SKILLS.glob("*/*/SKILL.md"))
    if not files:
        print("no skills found", file=sys.stderr)
        return 1
    problems: list[str] = []
    names: dict[str, Path] = {}
    for md in files:
        problems += check_skill(md)
        n = md.parent.name
        if n in names:
            problems.append(f"duplicate skill name: {n}")
        names[n] = md

    if "--json" in sys.argv:
        print(json.dumps({"skills": len(files), "problems": problems}, indent=2))
    else:
        print(f"{len(files)} skills checked")
        for p in problems:
            print("  FAIL", p)
        if not problems:
            print("all good")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
