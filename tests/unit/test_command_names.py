"""Contract test of desk/command_names: the desk command's three shared names stand in one file."""

import ast
import importlib.util
import sys
from pathlib import Path

from desk import command, command_names

ROOT = Path(__file__).resolve().parents[2]


def _desk_or_lab() -> set[str]:
    return {m for m in sys.modules if m.split(".")[0] in ("desk", "lab")}


def test_the_desk_commands_shared_names_stand_in_a_file_that_loads_nothing_of_the_desk() -> None:
    """The command gives the same three objects the file sets; the file imports no desk or lab."""
    for name in ("CAPITAL", "ROOT", "PREFLIGHTS"):
        assert getattr(command, name) is getattr(command_names, name)
    assert command.CAPITAL == 234_000
    assert command.ROOT == "desk" and command.PREFLIGHTS == "preflight.record"
    tree = ast.parse((ROOT / "desk" / "command_names.py").read_text(encoding="utf-8"))
    modules = {n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    modules |= {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    assert not {m for m in modules if m.split(".")[0] in ("desk", "lab")}
    before = _desk_or_lab()
    spec = importlib.util.spec_from_file_location("loaded_alone", command_names.__file__)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.CAPITAL == command.CAPITAL
    assert _desk_or_lab() == before
