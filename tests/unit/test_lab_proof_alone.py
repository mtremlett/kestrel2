"""A rung's kept proof hangs on every file that can change its answer, and on no other (RB-1044)."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from lab import judge, judge_counted, proof_alone
from lab import judge_board as jb
from lab.judge_kept import Store

SPAN = "lab/judge_rung_span.py"  #: the quickest rung, under a second


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    """A copy of the code a proof can load, for a test to change."""
    for part in ("lab", "desk"):
        left = shutil.ignore_patterns("__pycache__")
        shutil.copytree(proof_alone.OWN_TREE / part, tmp_path / part, ignore=left)
    return tmp_path


def _add(tree: Path, name: str, text: str) -> None:
    with (tree / name).open("a", encoding="utf-8") as out:
        out.write(text)


def _said(tree: Path) -> str:
    return proof_alone.ask(root=tree)[0]


def _direct() -> set[str]:
    """The modules the door and the rungs' own files import by name."""
    files = [proof_alone.OWN_TREE / "lab" / "judge.py"]
    files += (proof_alone.OWN_TREE / "lab").glob("judge_rung*.py")
    return {n for f in files for n in judge_counted._imports(f)}


def test_the_name_moves_with_what_a_proof_reads_and_with_nothing_else(tree: Path) -> None:
    was = _said(tree)
    _add(tree, "desk/command.py", "\n# another line\n")
    _add(tree, "lab/judge_board.py", "\n# another line\n")
    (tree / "lab" / "cards" / "planted.toml").write_text("", encoding="utf-8")
    assert _said(tree) == was, "a file no proof reads moved the name"
    assert "desk.venues" not in _direct() and "desk.orders_parts" not in _direct()
    for reached in (SPAN, "lab/worlds.py", "desk/venues.py", "desk/orders_parts.py"):
        _add(tree, reached, "\n# another line\n")
        now = _said(tree)
        assert now != was, f"{reached} can change an answer, and the name stood"
        was = now
    (tree / "lab" / "judge_rung_planted.py").write_text("", encoding="utf-8")
    assert _said(tree) != was, "a new rung's file is loaded by the door, and the name stood"


def test_a_data_file_read_on_loading_is_in_the_name(tree: Path) -> None:
    (tree / "docs").mkdir()
    (tree / "docs" / "marks.txt").write_text("1", encoding="utf-8")
    _add(tree, SPAN, "\nopen('docs/marks.txt').read()\n")
    was = _said(tree)
    (tree / "docs" / "marks.txt").write_text("2", encoding="utf-8")
    assert _said(tree) != was


def test_the_board_reads_a_proof_back_past_an_unrelated_change_and_makes_it_again_for_any_other(
    tree: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The real proof of one rung, kept by the board's own store."""
    monkeypatch.setattr(jb, "BOARD_RUNGS", tuple(r for r in jb.BOARD_RUNGS if r.name == "span"))
    asked: list[str] = []

    def ask(*args: str) -> list[str]:
        asked.extend(args)
        return real(*args, root=tree)

    real = proof_alone.ask
    monkeypatch.setattr(proof_alone, "ask", ask)
    store = Store(tmp_path / "kept")
    for change, made in ((None, 1), ("desk/command.py", 1), ("desk/venues.py", 2)):
        if change:
            _add(tree, change, "\n# another line\n")
        proof_alone.name.cache_clear()
        assert [r.name for r in jb._proved(store)] == ["span"]
        assert len(asked) == made, f"after {change}: made {asked}"
    monkeypatch.setattr(jb, "BOARD_RUNGS", (jb.BOARD_RUNGS[0]._replace(marks=()),))
    with pytest.raises(RuntimeError, match="span: proved alone, it is not the rung"):
        jb._proved(store)
    proof_alone.name.cache_clear()


@pytest.mark.parametrize(
    ("reach", "named"),
    [
        ("from desk import command", "desk.command: loaded only while proving"),
        ("open('desk/command.py')", "command.py: read only while proving"),
        ("import os; os.listdir('lab/cards')", "cards: read only while proving"),
        ("import subprocess, sys; subprocess.run([sys.executable, '-V'])", "a program started"),
        ("\n    try: open('desk/command.py')\n    except BaseException: pass", "command.py: read"),
    ],
)
def test_a_proof_that_reaches_past_its_name_is_red(tree: Path, reach: str, named: str) -> None:
    source = (tree / "lab" / "judge.py").read_text(encoding="utf-8")
    door = "    return tuple(r for r in rungs if not faults(r, table.get(r.name)))\n"
    assert source.count(door) == 1
    planted = source.replace(door, f"    {reach.strip()}\n{door}")
    (tree / "lab" / "judge.py").write_text(planted, encoding="utf-8")
    with pytest.raises(RuntimeError, match=re.escape(named)):
        proof_alone.ask("span", root=tree)


def test_pythons_own_folder_inside_the_tree_is_pythons_and_not_ours() -> None:
    """The desk's Python and its libraries live in a folder of the tree (`.venv`): numpy loads a
    part of itself only when first asked, and that is no file of ours."""
    watch = proof_alone.Watch()
    watch.python = (proof_alone.OWN_TREE / ".venv",)
    watch.fenced = True
    watch("open", (str(proof_alone.OWN_TREE / ".venv" / "numpy" / "random.py"), "r", 0))
    with pytest.raises(proof_alone.Unnamed):
        watch("open", (str(proof_alone.OWN_TREE / "lab" / "rung.py"), "r", 0))


def test_a_wrong_answer_is_said(tree: Path) -> None:
    source = (tree / "lab" / "judge.py").read_text(encoding="utf-8")
    assert source.count("ok / a.markets < a.rate") == 1
    planted = source.replace("ok / a.markets < a.rate", "True")
    (tree / "lab" / "judge.py").write_text(planted, encoding="utf-8")
    assert proof_alone.ask("span", root=tree)[-1] == "0"


def test_the_name_is_one_digest_and_nothing_else_is_said() -> None:
    """GitHub's kept proofs and the board's are both named by the first word said: a word printed by
    a file on loading would be one name for every tree, an old proof read back as this code's."""
    said = proof_alone.ask()
    assert len(said) == 1 and re.fullmatch("[0-9a-f]{64}", said[0]), said


def test_the_board_beside_the_ladder_changes_nothing_in_it() -> None:
    """The board's other modules, loaded beside the ladder, leave every name of it as it was: what
    is proved alone is what judges on the board."""
    state = (
        "import sys, numpy, lab.judge\n"
        "def state():\n"
        "    return {(m, k): (id(v), id(getattr(v, '__code__', 0)),"
        " repr(v) if isinstance(v, (dict, list, set)) else '')"
        " for m in ours for k, v in vars(sys.modules[m]).items() if k != '__builtins__'}\n"
        "ours = [m for m in sys.modules if m.startswith(('lab.', 'desk.'))]\n"
        "was = state(), numpy.geterr()\nimport lab.judge_board\n"
        "now = state(), numpy.geterr()\n"
        "assert was == now, [k for k in now[0] if now[0][k] != was[0].get(k)]\n"
    )
    ran = subprocess.run(  # noqa: S603 - this Python, on the text above
        [sys.executable, "-c", state],
        capture_output=True,
        text=True,
        timeout=300,
        cwd=proof_alone.OWN_TREE,
        check=False,
    )
    assert ran.returncode == 0, ran.stderr
    assert {r.name for r in jb.BOARD_RUNGS} == {r.name for r in judge.WRITTEN} | {"crash"}
