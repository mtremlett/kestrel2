"""A ship is stopped by a type fault, and by the tests GitHub's past reds link to its files."""

from __future__ import annotations

import io
import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

import check

GOOD = "def test_it() -> None:\n    assert True\n"
BAD = "def test_it() -> None:\n    assert 1 == 2, 'the ninth line is £9 wrong'\n"
CASES = (
    "import pytest\n\n\n@pytest.mark.parametrize('row', ['g1', 'g2'])\n"
    "def test_row(row: str) -> None:\n    assert row != 'g2'\n"
)


@pytest.fixture
def desk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A checkout whose past reds link messenger to test_far, store to test_near, rows to theirs."""
    table = {
        "desk/messenger": {"tests/unit/test_far.py::test_it": 3},
        "desk/store": {"tests/unit/test_near.py::test_it": 1},
        "lab/cards": {f"tests/unit/test_rows.py::test_row{check.ROW}": 2},
    }
    files = {
        "desk/messenger_parts.py": "PART: int = 1\n",
        "desk/store.py": "STORE = 1\n",
        "desk/other.py": "OTHER = 1\n",
        "lab/cards/g1.toml": "",
        "lab/cards/g2.toml": "",
        "tests/unit/test_far.py": BAD,
        "tests/unit/test_near.py": GOOD,
        "tests/unit/test_rows.py": CASES,
        "pyproject.toml": "[tool.pytest.ini_options]\naddopts = '-q'\n",
        check.REDS: json.dumps(table),
    }
    for name, text in files.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text, encoding="utf-8")
    monkeypatch.setattr(check, "ROOT", tmp_path)
    monkeypatch.setattr(check, "FAST", [])
    monkeypatch.setattr(check, "main_seconds", lambda: {"test_rows.py": 400.0})
    monkeypatch.setenv("PYTEST_XDIST_AUTO_NUM_WORKERS", "0")
    return tmp_path


def _ship(paths: list[str]) -> tuple[int, list[list[str]]]:
    """A ship of these paths, its own steps truly run: its answer, and the git it did."""
    did: list[list[str]] = []
    code = check.ship("t", ["*"], paths, "Ticks: x", check._check, did.append, "b")
    return code, did


def test_a_type_fault_in_a_changed_file_stops_the_ship_and_is_shown(
    desk: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """28 December: 18 of 85 rounds were a type fault GitHub was the first to see."""
    (desk / "desk/store.py").write_text("STORE: int = 'one'\n", encoding="utf-8")
    assert _ship(["desk/store.py"]) == (1, [])
    assert "store.py:1: error: Incompatible types" in capsys.readouterr().out
    (desk / "desk/store.py").write_text("STORE: int = 1\n", encoding="utf-8")
    code, did = _ship(["desk/store.py"])
    assert (code, len(did)) == (0, 4), "a sound change is not shipped"


def test_each_unit_tests_imports_are_found_when_its_types_are_asked_alone() -> None:
    """28 December: six sound tests were refused by --ship: `rehearsal` lies in tests/scenes, which
    mypy finds in the whole run, and in one file's own only when mypy_path names it."""
    said = tomllib.loads((check.ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    named = said["tool"]["mypy"]["mypy_path"].replace("$MYPY_CONFIG_FILE_DIR", str(check.ROOT))
    unit = check.ROOT / check.UNIT_DIR
    found = {p.stem for folder in (unit, Path(named)) for p in folder.glob("*.py")}
    ours = {p.stem for p in (check.ROOT / "tests").rglob("*.py")}
    for path in sorted(unit.glob("*.py")):
        asked = set(re.findall(r"(?m)^\s*(?:from|import) (\w+)", path.read_text(encoding="utf-8")))
        assert not (lost := (asked & ours) - found), f"{path.name}: {lost}"


def test_a_past_reds_test_runs_for_its_own_family_of_files_and_for_no_other(
    desk: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    far, near = "tests/unit/test_far.py", "tests/unit/test_near.py"
    typed = ("added types", ["mypy", "desk/other.py"])
    assert check.ship_steps(["desk/other.py", "desk/gone.py", "manifest/money.toml"]) == [typed]
    assert check.learnt_steps(["desk/messenger_parts.py"], {}, []) == [
        ("added past reds", [*check.ADDED_UNIT, far])
    ]
    assert check.learnt_steps(["desk/store.py"], {}, []) == [
        ("added past reds", [*check.ADDED_UNIT, near])
    ]
    assert check.learnt_steps(["desk/messenger_parts.py"], {}, [far]) == [], "run twice"
    assert check.learnt_steps(["docs/lanes/paper.md", "desk/other.py"], {}, []) == []
    assert _ship(["desk/messenger_parts.py"]) == (1, [])
    out = capsys.readouterr().out
    assert "the ninth line is £9 wrong" in out and "test session starts" not in out
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(io.BytesIO(), encoding="ascii"))
    assert _ship(["desk/messenger_parts.py"]) == (1, []), "a letter the output lacks ends it"
    odd = {"desk/store": dict.fromkeys(["desk/store.py::x", "-p", "tests/unit/../a.py", near], 1)}
    (desk / check.REDS).write_text(json.dumps(odd), encoding="utf-8")
    ((_, command),) = check.learnt_steps(["desk/store.py"], {}, [])
    assert command == [*check.ADDED_UNIT, near], "the table names a file that is no unit test"
    (desk / check.REDS).write_text(json.dumps({"desk/messenger": {far: 1}}), encoding="utf-8")
    (desk / far).unlink()
    assert check.learnt_steps(["desk/messenger_parts.py"], {}, []) == [], "a test gone from main"


def test_a_strategys_row_runs_its_own_cases_of_a_long_file(desk: Path) -> None:
    ((_, command),) = check.learnt_steps(["lab/cards/g1.toml"], check.main_seconds(), [])
    assert command[-3:] == ["tests/unit/test_rows.py", "-k", "g1"]
    assert _ship(["lab/cards/g1.toml"])[0] == 0, "stopped by another row's case"
    assert _ship(["lab/cards/g2.toml"]) == (1, [])
    (desk / "lab/cards/g3.toml").write_text("", encoding="utf-8")
    assert _ship(["lab/cards/g3.toml"])[0] == 0, "stopped for want of a case"


def test_the_reds_met_most_often_come_first_and_what_has_no_room_is_named(
    desk: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    unit = "tests/unit/test_"
    table = {f"{unit}far.py::test_it": 9, f"{unit}near.py::test_it": 2, f"{unit}rows.py::gone": 1}
    (desk / check.REDS).write_text(json.dumps({"desk/store": table}), encoding="utf-8")
    seconds = {"test_far.py": 20.0, "test_near.py": 15.0, "test_rows.py": 1.0}
    ((_, command),) = check.learnt_steps(["desk/store.py"], seconds, [])
    assert command == [*check.ADDED_UNIT, f"{unit}far.py", f"{unit}rows.py"]
    assert f"no room in 30 s: {unit}near.py::test_it" in capsys.readouterr().out
    long = {**seconds, "test_far.py": 400.0, "test_far.py::test_it": 6.0}
    ((_, command),) = check.learnt_steps(["desk/store.py"], long, [])
    assert command[-3] == f"{unit}far.py::test_it", "the red test of a long file is left out"


@pytest.mark.parametrize("text", [None, "", '{"desk/store": {"tests/', "[]", '{"desk": 1}', "{}"])
def test_with_no_table_or_a_torn_one_the_ship_is_as_it_was_and_says_so(
    text: str | None, desk: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (desk / check.REDS).unlink()
    if text is not None:
        (desk / check.REDS).write_text(text, encoding="utf-8")
    assert check.learnt_steps(["desk/messenger_parts.py"], {}, []) == []
    assert capsys.readouterr().out.count("NO PAST REDS READ") == 1


def test_the_added_seconds_are_capped_and_a_cut_is_told_and_a_red_before_it_still_stops(
    desk: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    hangs = "\n\ndef test_slow() -> None:\n    while True:\n        pass\n"
    far = desk / "tests/unit/test_far.py"
    monkeypatch.setattr(check, "ADDED_SECONDS", 3.0)
    step = [("added past reds", [*check.ADDED_UNIT, "tests/unit/test_far.py"])]
    far.write_text(GOOD + hangs, encoding="utf-8")
    assert check._check(step) == 0
    out = capsys.readouterr().out
    assert "CUT at 3 s, left to GitHub" in out and "test_far.py" in out
    assert "not finished" in out and "PASS" not in out, "a cut is told as a pass"
    monkeypatch.setattr(check, "ADDED_SECONDS", 12.0)
    far.write_text(BAD + hangs, encoding="utf-8")
    assert check._check(step) == 1
    assert "FAILED" in capsys.readouterr().out
    rooms: list[float] = []

    def five_seconds(name: str, _: list[str], room: float) -> tuple[str, int, float]:
        rooms.append(room)
        return name, 0, 5.0

    monkeypatch.setattr(check, "added", five_seconds)
    check._check([("added types", []), ("added rows", []), ("added past reds", [])])
    assert rooms == [12.0, 7.0, 2.0], "the steps do not share one cap"


def test_the_table_is_learnt_from_githubs_failed_logs() -> None:
    log = (
        "unit\tx\t2026 \x1b[31mFAILED\x1b[0m tests/unit/test_far.py::test_it[a b] - Error\n"
        "unit\tx\t2026 FAILED tests/unit/test_far.py::test_it[c] - AssertionError\n"
        "unit\tx\t2026 FAILED tests/unit/test_rows.py::test_row[g1] - Failed\n"
        "guards\tx\t2026 FAILED tests/guards/test_churn.py::test_it - AssertionError\n"
    )
    far, row = "tests/unit/test_far.py::test_it", "tests/unit/test_rows.py::test_row"
    reds = [
        (["desk/store_parts.py", "desk/store.py", "docs/lanes/grid.md"], log),
        (["desk/store.py", "lab/cards/g1.toml"], log),
        (["lab/tape.py"], "types\tx\t2026 lab/tape.py:1: error: no  [arg-type]"),
    ]
    assert check.learnt(reds) == {
        "desk/store": {far: 2, row: 1, f"{row}{check.ROW}": 1},
        "lab/cards": {far: 1, f"{row}{check.ROW}": 1},
    }


def test_a_table_is_kept_when_github_gives_too_little(
    desk: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    was = (desk / check.REDS).read_bytes()

    def github(command: list[str], **_: object) -> subprocess.CompletedProcess[bytes]:
        if "--log-failed" in command and command[3] != "1":
            raise subprocess.CalledProcessError(1, command)
        said = "desk/store.py" if "compare" in command[2] else "1 a\n2 b\n3 c\n"
        said = "FAILED tests/unit/test_far.py::test_it" if "run" in command else said
        return subprocess.CompletedProcess(command, 0, said.encode())

    monkeypatch.setattr(subprocess, "run", github)
    assert check.learn_reds() == 1
    assert (desk / check.REDS).read_bytes() == was
