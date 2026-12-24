---
name: license-header-audit
description: Use when source files need checking for SPDX or copyright license headers before release.
---

# License Header Audit

Walks a source tree and checks the first few lines of every file of the chosen
extensions for an `SPDX-License-Identifier:` tag or a copyright line. Reports
files with no header, and counts SPDX IDs found. It does not read LICENSE files,
check license compatibility, or rewrite headers.

## When to use

- Pre-release hygiene pass: every shipped source file should carry a license.
- After copying third-party code, verify headers were not stripped.
- Auditing a repo before open-sourcing to see which files lack a license.
- Checking that SPDX identifiers are consistent across a codebase.

Not for: legal review of license obligations, dependency licenses (use an SBOM
tool), or generated/vendored trees — exclude them via skip directories
(`.git`, `node_modules`, `vendor`, `__pycache__`, `dist`, `build` are skipped).

## Inputs

- `--root` directory to scan (default `.`).
- `--ext` comma-separated extensions (default: `.py .js .ts .go .java .rb .rs
  .cpp .c .h`).
- `--header-lines` how many leading lines to inspect (default 5).
- Optional `--json`.

## Steps

1. Run against the repo root with the extension list that matches the project.
2. Read `missing header` — these files have neither SPDX nor copyright in their
   opening lines.
3. Read the SPDX id counts to catch mixed licenses inside one project.
4. Decide per file: add `# SPDX-License-Identifier: MIT` (or project license)
   on line 1, or add the file to the ignore path if it is generated.
5. Re-run until the missing list is empty (or only deliberately excluded files).

## Expected output

Root path, files scanned, SPDX-tagged count, missing-header list (first 30 with
an overflow line), and per-SPDX-id counts. Exit code 1 when any file is missing
a header, 0 when clean.

## Worked example

```bash
$ python3 scripts/license_header_audit.py --root examples/sample_repo
License header audit: examples/sample_repo
files scanned   2
with SPDX       1
missing header  1
  - helper.py
  MIT: 1
```

`mathutils.py` declares MIT on line 1; `helper.py` has no header and is listed.

## Failure cases

- **Shebang before SPDX**: the header scan covers the first N lines, so a
  shebang on line 1 then SPDX on line 2 is fine. A long docstring pushing the
  header past line 5 needs `--header-lines 10`.
- **Generated files** (lockfiles, protobuf output) will be flagged; remove them
  from the extension set or accept the noise.
- **Non-standard extensions** (`.jsx`, `.vue`, `.sh`, `.sql`) are not scanned
  unless listed with `--ext`.
- **Binary or unreadable files** with matching extensions are read with
  `errors="ignore"` and can appear as missing.
- **Copyright-only headers** are counted as present but do not identify the
  license — the SPDX count will show the gap.

## Verify

```bash
python3 scripts/license_header_audit.py --self-test
```

The self-test builds a temp tree with an MIT-tagged file, a copyright-only
file, one file with neither, and a non-source file, then checks scanned count,
missing list, and SPDX tallies. Run on `examples/sample_repo` and confirm
`helper.py` is the only missing file.
