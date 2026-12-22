"""THE PLAN HAS ONE READER (his 22 Dec: "have cards always available"). A card may live in a file
of its own, docs/cards/<lane>/, which lab/plan_cards.py puts in its place in the plan. A module
that opens docs/PLAN.md itself would miss every such card in silence, so none may."""

from __future__ import annotations

import ast
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
READER = "lab/plan_cards.py"
#: the calls that read a file: a path's own, the builtin, and a guard's `git show`
READS = {"read_text", "read_bytes", "open", "_git", "git", "run", "check_output"}


def _direct_reads(source: str) -> list[int]:
    """The lines that read docs/PLAN.md: a reading call (a `git` one only when it shows a file)
    that names it, by its path or by a name `plan`."""
    found = []
    for call in (n for n in ast.walk(ast.parse(source)) if isinstance(n, ast.Call)):
        func = call.func
        name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
        parts = list(ast.walk(call))
        words = {str(n.value) for n in parts if isinstance(n, ast.Constant)}
        names = {n.id for n in parts if isinstance(n, ast.Name)}
        names |= {n.attr for n in parts if isinstance(n, ast.Attribute)}
        shows = name in {"read_text", "read_bytes", "open"} or "show" in words
        plan = names & {"plan", "PLAN"} or any(w.endswith("PLAN.md") for w in words)
        if name in READS and shows and plan:
            found.append(call.lineno)
    return sorted(set(found))


def test_no_module_reads_the_plan_but_through_render() -> None:
    listed = subprocess.run(  # noqa: S603
        ["git", "ls-files", "-co", "--exclude-standard", "*.py"],  # noqa: S607
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    #: one test holds the reader to the file itself
    own = {READER, "tests/unit/test_lab_plan_cards.py"}
    direct = {
        path: lines
        for path in listed
        if path not in own and (ROOT / path).is_file()
        if (lines := _direct_reads((ROOT / path).read_text(encoding="utf-8")))
    }
    assert not direct, (
        f"docs/PLAN.md opened directly, so a card in docs/cards is missed: {direct}. "
        "Read `rendered(root)` or `rendered_at(repo, ref)` of lab/plan_cards.py"
    )


@pytest.mark.parametrize(
    ("source", "caught"),
    [
        ('(ROOT / "docs" / "PLAN.md").read_text(encoding="utf-8")', True),
        ('open("docs/PLAN.md")', True),
        ("(root / progress.PLAN).read_bytes()", True),
        ("plan.read_text()", True),
        ('_git("show", f"{base}:docs/PLAN.md")', True),
        ('(ROOT / "docs" / "STATUS.md").read_text()', False),
        ('_git("diff", base, "--", "docs/PLAN.md")', False),
        ("rendered(ROOT)", False),
    ],
)
def test_a_planted_direct_read_is_caught(source: str, caught: bool) -> None:
    assert bool(_direct_reads(source)) is caught
