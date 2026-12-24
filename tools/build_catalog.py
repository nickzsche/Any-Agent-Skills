#!/usr/bin/env python3
"""Keep the README skill catalog in sync with skills/.

Usage:
  python3 tools/build_catalog.py            # rewrite the catalog block + header counts
  python3 tools/build_catalog.py --check    # exit 1 if README is stale
  python3 tools/build_catalog.py --self-test

The catalog table is regenerated between <!-- catalog:start --> / <!-- catalog:end --> and the
header line "**N skills across M categories**" is updated to match. Everything else in the
README is left untouched.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
START = "<!-- catalog:start -->"
END = "<!-- catalog:end -->"
CATEGORY_TITLES = {
    "3d-art": "3D art", "business": "Business", "data": "Data", "design": "Design",
    "devops": "DevOps", "education": "Education", "engineering": "Engineering",
    "everyday": "Everyday", "games": "Games", "security": "Security",
    "software": "Software", "writing": "Writing",
}
COUNT_LINE = re.compile(r"\*\*\d+ skills across \d+ categories\*\*")


def collect(root: Path) -> dict[str, list[str]]:
    cats: dict[str, list[str]] = {}
    for md in sorted(root.glob("skills/*/*/SKILL.md")):
        cats.setdefault(md.parent.parent.name, []).append(md.parent.name)
    for names in cats.values():
        names.sort()
    return cats


def title_for(cat: str) -> str:
    return CATEGORY_TITLES.get(cat, cat.replace("-", " ").capitalize())


def render_table(cats: dict[str, list[str]]) -> str:
    rows = [
        START,
        "| Category | Count | Skills |",
        "| --- | ---: | --- |",
    ]
    for cat in sorted(cats, key=title_for):
        names = cats[cat]
        links = " · ".join(
            f"[{n.replace('-', ' ')}](skills/{cat}/{n}/SKILL.md)" for n in names)
        rows.append(f"| [{title_for(cat)}](skills/{cat}/) | {len(names)} | {links} |")
    rows.append(END)
    return "\n".join(rows)


def apply(text: str, cats: dict[str, list[str]]) -> str:
    table = render_table(cats)
    if START in text and END in text:
        head, rest = text.split(START, 1)
        _, tail = rest.split(END, 1)
        text = head + table + tail
    else:  # first run: wrap the existing table, or append one if there is none
        lines = text.splitlines()
        first = next((i for i, l in enumerate(lines) if l.startswith("| Category |")), None)
        if first is None:
            text = text.rstrip("\n") + "\n\n## Browse all skills\n\n" + table + "\n"
        else:
            last = first
            while last + 1 < len(lines) and lines[last + 1].startswith("|"):
                last += 1
            lines[first:last + 1] = table.splitlines()
            text = "\n".join(lines) + "\n"
    total, ncat = sum(len(v) for v in cats.values()), len(cats)
    return COUNT_LINE.sub(f"**{total} skills across {ncat} categories**", text)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    if args.self_test:
        return self_test()

    root = Path.cwd() if (Path.cwd() / "skills").is_dir() else ROOT
    cats = collect(root)
    if not cats:
        print("no skills found", file=sys.stderr)
        return 2

    readme = root / "README.md"
    old = readme.read_text(encoding="utf-8") if readme.exists() else ""
    new = apply(old, cats)

    if args.check:
        print("README catalog is up to date" if new == old else
              "README catalog is STALE — run python3 tools/build_catalog.py")
        return 1 if new != old else 0
    if new != old:
        readme.write_text(new, encoding="utf-8")
        print(f"README updated: {sum(len(v) for v in cats.values())} skills, {len(cats)} categories")
    else:
        print("README already up to date")
    return 0


def self_test() -> int:
    import tempfile

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        for cat, name in (("software", "zeta-tool"), ("data", "alpha-report"),
                          ("software", "aa-first")):
            d = root / "skills" / cat / name
            d.mkdir(parents=True)
            (d / "SKILL.md").write_text(f"---\nname: {name}\ndescription: d\n---\n", encoding="utf-8")
        cats = collect(root)
        assert sorted(cats) == ["data", "software"], cats
        assert cats["software"] == ["aa-first", "zeta-tool"], cats["software"]

        readme = root / "README.md"
        readme.write_text(
            "# T\n\n**9 skills across 9 categories** · [x](#x)\n\n## Browse all skills\n\n"
            "| Category | Count | Skills |\n| --- | ---: | --- |\n| [Old](skills/old/) | 9 | x |\n\n"
            "## Add a skill\n\ntext\n", encoding="utf-8")
        new = apply(readme.read_text(encoding="utf-8"), cats)
        assert "**3 skills across 2 categories**" in new, new
        assert "| [Software](skills/software/) | 2 | [aa first](skills/software/aa-first/SKILL.md)" \
               " · [zeta tool](skills/software/zeta-tool/SKILL.md) |" in new, new
        assert "[Old](skills/old/) | 9 | x" not in new
        assert "## Add a skill" in new and new.index("| Category |") < new.index("## Add a skill")
        readme.write_text(new, encoding="utf-8")
        assert apply(readme.read_text(encoding="utf-8"), cats) == new, "not idempotent"

        # adding a skill changes the table and the counts
        d = root / "skills" / "games" / "new-game"
        d.mkdir(parents=True)
        (d / "SKILL.md").write_text("---\nname: new-game\ndescription: d\n---\n", encoding="utf-8")
        nxt = apply(new, collect(root))
        assert "**4 skills across 3 categories**" in nxt and "| [Games](skills/games/) | 1 |" in nxt
    print("self-test ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
