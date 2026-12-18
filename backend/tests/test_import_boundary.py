"""The service package must never import the simulator (hidden rule isolation)."""

from __future__ import annotations

import ast
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text())
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module)
    return found


def test_service_never_imports_sim() -> None:
    offenders = []
    for py in (SRC / "tme").rglob("*.py"):
        for mod in _imports(py):
            if mod == "tme_sim" or mod.startswith("tme_sim."):
                offenders.append(f"{py.relative_to(SRC)} imports {mod}")
    assert not offenders, offenders


def test_hidden_rule_only_referenced_from_sim_and_scripts() -> None:
    hits = [
        str(p.relative_to(SRC))
        for p in (SRC / "tme").rglob("*.py")
        if "hidden_rule" in p.read_text() or "HiddenRule" in p.read_text()
    ]
    assert hits == []
