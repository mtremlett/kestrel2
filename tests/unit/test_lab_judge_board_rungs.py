"""The board names no rung: it asks each rung through that rung's own file."""

import ast
from pathlib import Path

SHARED = Path("lab/judge_board.py")


def test_the_board_imports_no_rung_file_and_asks_each_rung_through_its_own_file() -> None:
    """A new rung is a new file: the board reads no rung module by name, so a rung box never
    needs the board file and two rung boxes claim no shared file."""
    tree = ast.parse(SHARED.read_text(encoding="utf-8"))
    named = sorted(
        {a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) for a in n.names}
        | {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    )
    rungs = [n for n in named if n.split(".")[-1].startswith("judge_rung_")]
    assert rungs == [], f"the board names rung files {rungs}: ask each through its own file"
