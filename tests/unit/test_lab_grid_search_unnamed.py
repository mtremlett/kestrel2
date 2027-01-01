"""grid_search: every grid module of the fast engine is answered by the cell or named with why."""

import ast
from pathlib import Path

import pytest

import lab
from lab import grid_search

LAB = Path(lab.__file__).parent


def _asked_by_the_cell() -> set[str]:
    """The names the cell imports from lab, by either form of import."""
    named: set[str] = set()
    for node in ast.walk(ast.parse((LAB / "cell.py").read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.module == "lab":
            named |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom) and (node.module or "").startswith("lab."):
            named.add(str(node.module).split(".")[1])
    return named


def _unnamed(folder: Path, elsewhere: dict[str, str]) -> list[str]:
    asked = _asked_by_the_cell()
    found = sorted(path.stem for path in folder.glob("grid_*.py"))
    return [name for name in found if name not in asked and not elsewhere.get(name, "").strip()]


def test_lab_grid_search_names_every_grid_module_the_cell_does_not_answer(tmp_path: Path) -> None:
    elsewhere: dict[str, str] = getattr(grid_search, "ELSEWHERE", {})
    left_out = _unnamed(LAB, elsewhere)
    assert not left_out, f"grid modules neither asked by the cell nor named with why: {left_out}"
    stale = [n for n in elsewhere if n in _asked_by_the_cell() or not (LAB / f"{n}.py").exists()]
    assert not stale, f"named as left out, yet asked by the cell or gone: {stale}"
    (tmp_path / "grid_planted.py").write_text("", encoding="utf-8")
    assert _unnamed(tmp_path, elsewhere) == ["grid_planted"]


def test_the_search_refuses_a_name_that_is_no_family_and_says_where_it_is_searched() -> None:
    with pytest.raises(ValueError, match="searched by grid_orb_search"):
        grid_search.main(["grid_orb", "VUSA"], {})
    with pytest.raises(ValueError, match="nonsense: no family of that name"):
        grid_search.main(["nonsense", "VUSA"], {})
