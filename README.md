# Any-Agent-Skills

Original, reusable **Agent Skills** — one folder per skill, `skills/<category>/<skill-name>/SKILL.md`.

Every skill is framework-agnostic (Claude Code, Codex, Hermes, any agent that reads SKILL.md).
Each one states when to use it, the inputs it needs, concrete steps, the expected output, a worked
example, a failure case, and how to verify success. Scripts are Python 3 stdlib unless noted, and
each has been run on sample data before publishing.

## Layout

```
skills/
  <category>/<skill-name>/
    SKILL.md          # frontmatter: name + description, then the instructions
    scripts/          # optional, only when a script makes the task reliable
```

## Validate before committing

```bash
python3 tools/validate_skills.py
```

Checks frontmatter YAML, that the folder name matches `name`, that any referenced script exists,
and that no obvious secret strings are committed.

## Categories used so far

software · data · design · games · engineering · education · business · writing · everyday · 3d-art
