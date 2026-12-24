#!/usr/bin/env python3
"""Detect import cycles among Python modules in a directory tree.

Usage:
  python3 import_cycle_detector.py src/ [--json]
  python3 import_cycle_detector.py --self-test

Only imports that resolve to files inside the given tree count; stdlib/third-party
imports are ignored. Exit 0 when acyclic, 1 when cycles exist, 2 on IO errors.
"""
from __future__ import annotations

import argparse
import ast
import json
import sys
from pathlib import Path


def module_name(root: Path, path: Path) -> str:
    rel = path.relative_to(root).with_suffix("")
    parts = list(rel.parts)
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def resolve_import(node: ast.AST, current: str, is_package: bool,
                   known: set[str]) -> list[str]:
    targets: list[str] = []
    if isinstance(node, ast.Import):
        for alias in node.names:
            targets.append(alias.name)
    elif isinstance(node, ast.ImportFrom):
        base = node.module or ""
        if node.level:
            pkg_parts = current.split(".")[:-1] if not is_package else current.split(".")
            if node.level > 1:
                pkg_parts = pkg_parts[:-(node.level - 1)] if node.level - 1 <= len(pkg_parts) else []
            base = ".".join(pkg_parts + ([base] if base else []))
        for alias in node.names:
            if alias.name == "*":
                continue
            cand = f"{base}.{alias.name}" if base else alias.name
            targets.append(cand)
            targets.append(base)
        targets.append(base)
    # keep only modules that exist locally, preferring the most specific match
    matched = [t for t in targets if t in known]
    # drop entries that are prefixes of other matched entries (import a.b imports a too)
    if len(matched) > 1:
        longest = max(matched, key=len)
        if longest.startswith(tuple(m + "." for m in matched if m != longest)):
            matched = [longest]
    return matched


def build_graph(root: Path) -> tuple[dict[str, list[str]], dict[str, Path]]:
    files = sorted(p for p in root.rglob("*.py") if p.is_file() and "__pycache__" not in p.parts)
    nodes: dict[str, Path] = {}
    for f in files:
        nodes[module_name(root, f)] = f
    # top-level package roots may not have __init__.py; still use full module names
    known = set(nodes)
    known |= {n.rsplit(".", 1)[0] for n in nodes if "." in n}
    graph: dict[str, list[str]] = {n: [] for n in nodes}
    for name, path in nodes.items():
        try:
            tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"), str(path))
        except SyntaxError:
            continue
        is_pkg = path.name == "__init__.py"
        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                for tgt in resolve_import(node, name, is_pkg, known):
                    if tgt in nodes and tgt not in graph[name]:
                        graph[name].append(tgt)
    return graph, nodes


def find_cycles(graph: dict[str, list[str]]) -> list[list[str]]:
    """Tarjan SCC; returns each cycle as a sorted node list in a stable order."""
    index = 0
    stack: list[str] = []
    on_stack: set[str] = set()
    idx: dict[str, int] = {}
    low: dict[str, int] = {}
    cycles: list[list[str]] = []

    def strongconnect(v: str) -> None:
        nonlocal index
        idx[v] = low[v] = index
        index += 1
        stack.append(v)
        on_stack.add(v)
        for w in graph.get(v, []):
            if w not in idx:
                strongconnect(w)
                low[v] = min(low[v], low[w])
            elif w in on_stack:
                low[v] = min(low[v], idx[w])
        if low[v] == idx[v]:
            comp = []
            while True:
                w = stack.pop()
                on_stack.remove(w)
                comp.append(w)
                if w == v:
                    break
            if len(comp) > 1 or v in graph.get(v, []):
                cycles.append(sorted(comp))

    for v in sorted(graph):
        if v not in idx:
            strongconnect(v)
    return sorted(cycles)


def render(cycles: list[list[str]], node_count: int) -> str:
    if not cycles:
        return f"no import cycles in {node_count} module(s)"
    lines = []
    for comp in cycles:
        lines.append("cycle: " + " -> ".join(comp) + f" -> {comp[0]}")
    lines.append(f"{len(cycles)} cycle(s) in {node_count} module(s)")
    return "\n".join(lines)


def self_test() -> int:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        pkg = root / "app"
        pkg.mkdir()
        (pkg / "__init__.py").write_text("")
        (pkg / "a.py").write_text("import os\nfrom . import b\n")
        (pkg / "b.py").write_text("from .c import thing\n")
        (pkg / "c.py").write_text("from .a import other\n")
        (pkg / "d.py").write_text("import json\nfrom .b import thing\n")
        graph, nodes = build_graph(root)
        assert set(nodes) == {"app", "app.a", "app.b", "app.c", "app.d"}
        assert "app.b" in graph["app.a"] and "os" not in " ".join(graph["app.a"])
        cycles = find_cycles(graph)
        assert cycles == [["app.a", "app.b", "app.c"]], cycles
        out = render(cycles, len(nodes))
        assert "1 cycle(s) in 5 module(s)" in out and "app.a -> app.b -> app.c -> app.a" in out
        # Acyclic graph
        graph["app.c"] = []
        assert find_cycles(graph) == []
        assert render([], 3) == "no import cycles in 3 module(s)"
        # Self import counts as a cycle
        g2 = {"m": ["m"]}
        assert find_cycles(g2) == [["m"]]
        # Syntax error file is skipped, not fatal
        (pkg / "bad.py").write_text("def broken(:\n")
        graph2, _ = build_graph(root)
        assert "app.bad" in graph2
    # Absolute local import resolves to the local module
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "top.py").write_text("import helper\n")
        (root / "helper.py").write_text("import top\n")
        g, _ = build_graph(root)
        assert find_cycles(g) == [["helper", "top"]]
    print("self-test ok")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("path", nargs="?")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        self_test()
        return 0
    if not args.path:
        ap.error("directory required (or --self-test)")
    root = Path(args.path)
    if not root.is_dir():
        print(f"error: not a directory: {root}", file=sys.stderr)
        return 2
    try:
        graph, nodes = build_graph(root)
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    cycles = find_cycles(graph)
    if args.json:
        print(json.dumps({"modules": len(nodes), "cycles": cycles,
                          "edges": {k: sorted(v) for k, v in graph.items()}}, indent=2))
    else:
        print(render(cycles, len(nodes)))
    return 1 if cycles else 0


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
