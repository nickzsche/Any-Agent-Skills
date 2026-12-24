#!/usr/bin/env python3
"""Write the catalog.json that https://nickzsche.github.io/skills/ loads.

Usage:
  python3 tools/build_site_catalog.py              # print the JSON
  python3 tools/build_site_catalog.py --out FILE   # write it to FILE
  python3 tools/build_site_catalog.py --self-test
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from build_catalog import ROOT, collect, title_for
from validate_skills import parse_frontmatter

GITHUB = "https://github.com/nickzsche/Any-Agent-Skills/blob/main/"


def build(root: Path) -> list[dict]:
    out = []
    for cat, names in sorted(collect(root).items()):
        for name in names:
            path = f"skills/{cat}/{name}/SKILL.md"
            meta = parse_frontmatter((root / path).read_text(encoding="utf-8"))
            if not meta or not meta.get("description"):
                raise ValueError(f"{path}: no description in frontmatter")
            scripts = (root / path).parent / "scripts"
            out.append({
                "name": name,
                "description": meta["description"],
                "category": cat,
                "category_title": title_for(cat),
                "path": path,
                "has_script": scripts.is_dir() and any(p.is_file() for p in scripts.iterdir()),
                "github_url": GITHUB + path,
            })
    return out


def self_test() -> int:
    import tempfile

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        for cat, name, script in (("software", "zeta", True), ("3d-art", "alpha", False)):
            d = root / "skills" / cat / name
            (d / "scripts").mkdir(parents=True)  # an empty scripts/ is not a script
            if script:
                (d / "scripts" / "z.py").write_text("", encoding="utf-8")
            (d / "SKILL.md").write_text(
                f"---\nname: {name}\ndescription: Use when a: b \"c\" ğ\n---\n", encoding="utf-8")
        got = build(root)
        assert [s["name"] for s in got] == ["alpha", "zeta"], got
        assert got[0] == {
            "name": "alpha", "description": 'Use when a: b "c" ğ', "category": "3d-art",
            "category_title": "3D art", "path": "skills/3d-art/alpha/SKILL.md", "has_script": False,
            "github_url": "https://github.com/nickzsche/Any-Agent-Skills/blob/main/"
                          "skills/3d-art/alpha/SKILL.md"}, got[0]
        assert got[1]["has_script"] is True
        (root / "skills/software/zeta/SKILL.md").write_text("no frontmatter", encoding="utf-8")
        try:
            build(root)
        except ValueError as e:
            assert "zeta" in str(e)
        else:
            raise AssertionError("broken frontmatter accepted")
    print("self-test ok")
    return 0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path)
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)
    if args.self_test:
        return self_test()
    try:
        skills = build(ROOT)
        if not skills:
            raise ValueError("no skills found")
        text = json.dumps(skills, ensure_ascii=False, indent=1) + "\n"
        if args.out:
            args.out.write_text(text, encoding="utf-8")
            print(f"{args.out}: {len(skills)} skills")
        else:
            sys.stdout.write(text)
    except OSError as e:
        print(f"error: {e.filename}: {e.strerror}", file=sys.stderr)
        return 2
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
