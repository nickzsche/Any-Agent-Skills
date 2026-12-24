---
name: import-cycle-detector
description: Use when you need to find circular import cycles among Python modules in a package or repo tree before untangling them.
---

# Import Cycle Detector

Circular imports show up as `ImportError: cannot import name ...` at runtime, but the
cycle is already in the source. This parses every `.py` file under a directory with
`ast`, resolves imports that point at local modules (including relative imports), and
reports strongly connected components of size ≥ 2 plus self-imports.

## When to use

- Debugging a circular import error and wanting the full cycle, not the first traceback.
- Reviewing a refactor that moves modules between packages.
- Adding a CI gate that blocks new import cycles (`exit 1` on cycles).
- Understanding the module graph of an unfamiliar codebase.
- Checking that a new `__init__.py` export does not introduce a cycle.

Not for: execution-time `sys.path` tricks, dynamic imports (`importlib.import_module`),
cycles through third-party packages, or C/extension modules. Also not a layering rule
checker (it finds cycles, not "ui must not import db").

## Inputs

- A directory root containing Python files (packages or loose modules).
- Optional `--json` to dump modules, edges and cycles.

Matching is by dotted module name relative to the root: `app/b.py` → `app.b`, and
`app/__init__.py` → `app`. Stdlib and installed packages are ignored because they do
not resolve to files under the root.

## Steps

1. **Run the detector** on the source root (not the repository root, to avoid tests and
   virtualenvs):

   ```bash
   python3 scripts/import_cycle_detector.py src/
   ```

2. **Read each cycle** — the reported cycle is a sorted component such as
   `app.a -> app.b -> app.c -> app.a`; every module in it is part of the same strongly
   connected component. Order inside the printed loop is alphabetical, not the exact
   runtime import chain.
3. **Break the cycle at the cheapest edge**:
   - Move shared types/constants to a lower-level module both can import.
   - Import inside the function that uses it (local import) when startup order matters.
   - Use `TYPE_CHECKING` for type-only imports.
   - Convert `from .a import x` to `import app.a` only if you need module-level access —
     usually the local import is the clean fix.
4. **Re-run** after each change; cycles disappear one component at a time.
5. **Use `--json`** for tooling: `edges` maps each module to its local imports, so you
   can diff the graph in CI or generate a diagram.

## Expected output

```
cycle: app.a -> app.b -> app.c -> app.a
1 cycle(s) in 5 module(s)
```

Exit status: 0 when the graph is acyclic, 1 when any cycle exists (self-import
included), 2 on unreadable/non-directory paths.

## Worked example

`examples/app/` has `a.py` importing `b`, `b.py` importing `c`, `c.py` importing `a`,
and `d.py` importing `b` (which is fine on its own):

```bash
$ python3 scripts/import_cycle_detector.py examples/
cycle: app.a -> app.b -> app.c -> app.a
1 cycle(s) in 5 module(s)
```

The in-process `import os` in `a.py` and `import json` in `d.py` are ignored because
they do not resolve under the root. Breaking the edge `c.py → a.py` (moving the shared
symbol out or importing inside a function) leaves a clean DAG and exit 0.

## Failure cases

- **Dynamic imports** via `importlib` or `__import__` are not seen; search for them
  manually if the runtime cycle does not appear in the report.
- **`from pkg import submodule`**: if both `pkg` and `pkg.submodule` are modules, the
  more specific `pkg.submodule` edge is kept and the prefix is dropped; `__init__.py`
  re-exports can therefore appear as a single edge.
- **Name shadowing**: a local module named like a stdlib module (`json.py`) shadows
  stdlib in real life; the resolver will link it as local, which matches Python's own
  precedence for the root directory.
- **Namespace packages** (directories without `__init__.py`): dotted names still work,
  but runtime import behavior depends on `sys.path` setup.
- **Syntax errors** are skipped silently for that file (it is still counted as a
  module, with no outgoing edges).
- **Excluded dirs**: `__pycache__` is excluded; `tests/`, `venv/`, `.venv/` are not —
  point the tool at the package directory, or cycles across tests will show up.
- **Conditional imports** inside `if TYPE_CHECKING:` still count, because the parse is
  syntactic.

## Verify

```bash
python3 scripts/import_cycle_detector.py --self-test
```

Builds a temporary package with a 3-module cycle, an acyclic importer, and a syntax
error file; asserts relative and absolute resolution, stdlib exclusion, the exact
cycle component, acyclic output, self-import detection, syntax-error tolerance and
rendering.
