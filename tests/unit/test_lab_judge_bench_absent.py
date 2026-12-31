"""lab/judge_bench.py is called by no program (root-blocker row RB-1238): it stays deleted."""

from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NAME = "judge_bench"


def _imported(path: Path) -> list[str]:
    found: list[str] = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8-sig"))):
        if isinstance(node, ast.Import):
            found += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            found += [node.module or "", *(f"{node.module or ''}.{a.name}" for a in node.names)]
    return found


def test_the_module_and_its_manifest_line_are_absent_and_nothing_imports_it() -> None:
    assert not (ROOT / "lab" / f"{NAME}.py").exists(), f"lab/{NAME}.py is still there"
    listed = (ROOT / "manifest" / "rungs.toml").read_text(encoding="utf-8")
    assert f"lab/{NAME}.py" not in listed
    files = [p for top in ("desk", "lab", "tests") for p in (ROOT / top).rglob("*.py")]
    files += list(ROOT.glob("*.py"))
    users = [p.name for p in files if any(m.split(".")[-1] == NAME for m in _imported(p))]
    assert users == [], f"{NAME} is still imported by {users}"
