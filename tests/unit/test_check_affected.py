"""ONLY WHAT A CHANGE CAN ALTER IS RUN ON GITHUB (his 27 Dec 2026: "only test what was touched").
`check.affected` chooses the unit test files; here is each way a test can come to read a file, and
each way the choice could fail, which must bring more tests, never fewer."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from test_check import _small_desk

import check

DESK = {
    "check.py": "from lab import plan_cards\n",
    "desk/__init__.py": "",
    "lab/__init__.py": "",
    "desk/price.py": "PRICE = 1\n",
    "desk/order.py": "def send():\n    from desk import price\n    return price.PRICE\n",
    "desk/alone.py": "ALONE = 1\n",
    "desk/rule_alone.py": "RULE = 1\n",
    "lab/plan_cards.py": "",
    "lab/board.py": (
        "import importlib\nimport pkgutil\nimport lab\n\n\ndef rungs():\n"
        "    names = [m.name for m in pkgutil.iter_modules(lab.__path__)]\n"
        "    return [importlib.import_module(n) for n in names if n.startswith('rung_')]\n"
    ),
    "lab/rung_luck.py": "RUNG = 1\n",
    "lab/rows.py": (
        "from pathlib import Path\n\nCARDS = Path(__file__).with_name('cards')\n"
        "BOOK = Path(__file__).with_name('book.toml')\n\n\n"
        "def rows():\n    return sorted(CARDS.glob('*.toml'))\n"
    ),
    "lab/uses_rows.py": "from lab.rows import rows\n",
    "lab/book.toml": "",
    "lab/unread.toml": "",
    "lab/other.csv": "",
    "lab/other_reader.py": "OTHER = 'lab/other.csv'\n",
    "lab/cards/g1.toml": "",
    "lab/marks.py": (
        "from pathlib import Path\n\n\ndef _sources():\n"
        "    return sorted(Path(__file__).parent.parent.glob('desk/*.py'))\n\n\n"
        "def mark():\n    return len(_sources())\n\n\ndef other():\n    return 1\n"
    ),
    "lab/cell.py": (
        "import os\nfrom pathlib import Path\n\nROOT = Path(__file__).parents[1]\n"
        "KEYS = [p.read_bytes() for p in ROOT.glob('lab/*.py')]\n"
    ),
    "manifest/money.toml": "",
    "docs/STATUS.md": "",
    "docs/lanes/money.md": "",
    "tests/unit/conftest.py": "",
    "tests/unit/helper.py": "from desk import price\n",
    "tests/unit/test_order.py": "from desk.order import send\n",
    "tests/unit/test_helped.py": "import helper\n",
    "tests/unit/test_named.py": (
        "def test_a(monkeypatch):\n    monkeypatch.setattr('desk.price.PRICE', 2)\n"
    ),
    "tests/unit/test_started.py": "CODE = 'from desk import order, price; print(price)'\n",
    "tests/unit/test_board.py": "from lab.board import rungs\n",
    "tests/unit/test_rows.py": "from lab import uses_rows\n",
    "tests/unit/test_tree.py": (
        "from pathlib import Path\n\nROOT = Path(__file__).parents[2]\n\n\ndef test_all():\n"
        "    assert [p.read_text() for p in ROOT.glob('desk/*.py')]\n"
    ),
    "tests/unit/test_marks.py": (
        "from lab import marks\n\n\ndef test_m():\n    assert marks.mark()\n"
    ),
    "tests/unit/test_marks_other.py": (
        "from lab import marks\n\n\ndef test_o():\n    assert marks.other()\n"
    ),
    "tests/unit/test_manifest.py": (
        "from pathlib import Path\n\nLANES = Path(__file__).parents[2] / 'manifest'\n\n\n"
        "def test_l():\n    assert list(LANES.glob('*.toml'))\n"
    ),
    "tests/unit/test_doc.py": "DOC = 'docs/STATUS.md'\n",
    "tests/unit/test_both.py": (
        "from pathlib import Path\n\nOWN = Path(__file__).parents[2] / 'lab'\n\n\ndef test_b():\n"
        "    assert [*OWN.glob('*.py'), *(OWN.parent / 'desk').glob('*.py')]\n"
    ),
    "tests/unit/test_cell.py": "from lab import cell\n",
    "tests/unit/test_far.py": "",
}


@pytest.fixture
def desk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    for name, text in DESK.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text, encoding="utf-8")
    monkeypatch.setattr(check, "ROOT", tmp_path)
    monkeypatch.setattr(check, "IMPORTS", tmp_path / "kept.json")
    monkeypatch.setattr(check, "_KNOWN", {})
    monkeypatch.setattr(check, "lived", lambda _: False)
    return tmp_path


def _chosen(*paths: str) -> set[str]:
    got = check.affected(list(paths))
    assert got is not None, f"{paths} brings every test"
    return {t.removeprefix("tests/unit/test_").removesuffix(".py") for t in got}


#: three test files that read desk/ as text, one of them lab/ too: any change there brings them
TREE = {"tree", "marks", "both"}


@pytest.mark.parametrize(
    ("path", "tests"),
    [
        #: through a module, a helper, a name in a string, a program in a string
        ("desk/price.py", {"order", "helped", "named", "started", *TREE}),
        ("desk/order.py", {"order", "started", *TREE}),
        ("desk/alone.py", TREE),
        ("desk/__init__.py", {"order", "helped", "named", "started", *TREE}),
        #: found by the start of its name, never imported
        ("lab/rung_luck.py", {"board", "both"}),
        #: a folder's rows and a table, read by a module two imports away
        ("lab/cards/g1.toml", {"rows"}),
        ("lab/book.toml", {"rows"}),
        ("manifest/money.toml", {"manifest"}),
        ("tests/unit/helper.py", {"helped"}),
        ("tests/unit/test_far.py", {"far"}),
        ("docs/STATUS.md", {"doc"}),
        ("docs/lanes/money.md", set()),
    ],
)
@pytest.mark.usefixtures("desk")
def test_a_change_brings_every_test_that_can_read_it_and_no_other(
    path: str, tests: set[str]
) -> None:
    assert _chosen(path) == tests


def test_a_new_or_deleted_module_brings_who_reads_it(desk: Path) -> None:
    """The tests of a module that is gone would fail to load it: they are the ones to run. git is
    asked for a moved file's old path too."""
    (desk / "desk" / "order.py").unlink()
    assert _chosen("desk/order.py") == {"order", "started", *TREE}
    (desk / "lab" / "cards" / "g1.toml").unlink()
    assert _chosen("lab/cards/g1.toml") == {"rows"}
    (desk / "lab" / "rung_new.py").write_text("RUNG = 2\n", encoding="utf-8")
    assert _chosen("lab/rung_new.py") == {"board", "both"}


def test_what_another_check_kept_of_the_files_is_not_believed(
    desk: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Seen on 27 Dec while this was built: files kept in an older form were read as reading
    nothing, and the choice fell from 17 test files to 3."""
    want = _chosen("desk/price.py")
    by, kept = json.loads((desk / "kept.json").read_text(encoding="utf-8"))
    empty: dict[str, list[list[str]]] = {name: [[], []] for name in kept}
    for told, chosen in (("another", want), (by, {"price"} & want)):
        (desk / "kept.json").write_text(json.dumps([told, empty]), encoding="utf-8")
        monkeypatch.setattr(check, "_KNOWN", {})
        assert _chosen("desk/price.py") == chosen


WALKS = {
    "names no start": (
        "import pkgutil\n\n\ndef test_w():\n    import desk.incidents as registry\n"
        "    assert [m.name for m in pkgutil.iter_modules(registry.__path__)]\n"
    ),
    "loads what it is told": (
        "from lab import door\n\n\ndef test_w():\n    assert door.load(__name__)\n"
    ),
}


@pytest.mark.parametrize("how", WALKS)
def test_a_loader_that_names_nothing_it_could_find_reaches_the_whole_package(
    how: str, desk: Path
) -> None:
    """test_simcity_incidents.py walks desk/incidents/ to catch a new module nobody registered:
    the very module that brought no test (blind review of #8045)."""
    for name, text in {
        "desk/incidents/__init__.py": "",
        "desk/incidents/newx.py": "",
        "lab/door.py": (
            "import importlib\n\n\ndef load(name):\n    return importlib.import_module(name)\n"
        ),
        "tests/unit/test_walk.py": WALKS[how],
    }.items():
        (desk / name).parent.mkdir(exist_ok=True)
        (desk / name).write_text(text, encoding="utf-8")
    assert "walk" in _chosen("desk/incidents/newx.py")
    assert ("walk" in _chosen("desk/alone.py")) == (how == "loads what it is told")


def test_a_new_incident_of_the_real_desk_brings_the_test_that_looks_for_it() -> None:
    got = check.affected(["desk/incidents/newx.py"])
    assert got is not None and "tests/unit/test_simcity_incidents.py" in got


@pytest.mark.parametrize(
    "listed",
    ["(ROOT / 'desk').iterdir()", "os.scandir(ROOT / 'desk')", "os.listdir(ROOT / 'desk')"]
    + ["os.walk(ROOT / 'desk')", "handed.every(ROOT / 'desk')", "handed.every(ROOT)"],
)
def test_a_folder_listed_with_no_pattern_is_read_whole(listed: str, desk: Path) -> None:
    """Listed here, or by a function of a module that is handed the folder."""
    handed = "def every(folder):\n    return [f for f in folder.iterdir()]\n"
    (desk / "lab" / "handed.py").write_text(handed, encoding="utf-8")
    head = "import os\nfrom pathlib import Path\n\nfrom lab import handed\n\n"
    test = f"ROOT = Path(__file__).parents[2]\n\n\ndef test_l():\n    assert list({listed})\n"
    (desk / "tests/unit/test_lists.py").write_text(head + test, encoding="utf-8")
    other = head + "\ndef test_o(tmp_path):\n    assert not handed.every(tmp_path)\n"
    (desk / "tests/unit/test_lists_own.py").write_text(other, encoding="utf-8")
    assert _chosen("desk/alone.py") == {"lists", *TREE}


def test_what_the_ladders_cell_reads_besides_code_brings_its_tests(desk: Path) -> None:
    """Its walk of the code, made only to key results, is the one reading left out (KEYED)."""
    assert "cell" not in _chosen("lab/marks.py")
    with (desk / "lab" / "cell.py").open("a", encoding="utf-8") as out:
        out.write("BOOK = (ROOT / 'lab' / 'book.toml').read_text()\n")
    assert _chosen("lab/book.toml") == {"cell", "rows"}


def test_a_moved_file_is_its_old_path_and_its_new(monkeypatch: pytest.MonkeyPatch) -> None:
    asked: list[tuple[str, ...]] = []

    def git(*said: str) -> list[str]:
        asked.append(said)
        return []

    monkeypatch.setattr(check, "_git", git)
    check.changed("base")
    assert ("diff", "--name-only", "--no-renames", "base") in asked


@pytest.mark.parametrize(
    "paths",
    [
        [],
        ["check.py"],
        ["BUDGET.json"],
        ["pyproject.toml"],
        ["requirements.txt"],
        ["manifest.toml"],
        ["tests/unit/conftest.py"],
        [".github/workflows/check.yml"],
        ["lab/plan_cards.py"],
        ["lab/unread.toml"],
        ["lab/other.csv"],
        ["tests/unit/rows.csv"],
        ["desk/alone.py", "somewhere/new.txt"],
    ],
)
@pytest.mark.usefixtures("desk")
def test_what_the_choice_does_not_know_brings_every_test(paths: list[str]) -> None:
    assert check.affected(paths) is None


def test_an_import_by_place_brings_every_test(desk: Path) -> None:
    """No rule here follows `from . import x`, and lab/cell.py refuses to load beside one."""
    (desk / "desk" / "alone.py").write_text("from . import price\n", encoding="utf-8")
    assert check.affected(["desk/alone.py"]) is None


@pytest.mark.parametrize("said", ["", " ", "whole", "tests/unit/test_gone.py", "none of them"])
def test_a_share_told_nothing_it_knows_runs_every_test(
    said: str, desk: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An answer lost between GitHub's jobs is never taken for a small choice."""
    monkeypatch.setenv("KESTREL2_TESTS", said)
    ran = [
        a
        for part in (1, 2)
        for _, command in check.share(["pytest", check.UNIT_DIR], part, 2)
        for a in command
        if a.startswith("tests/")
    ]
    assert sorted(ran) == sorted(f"tests/unit/{f.name}" for f in desk.rglob("test_*.py"))


@pytest.mark.usefixtures("desk")
def test_a_choice_is_run_once_across_its_shares_and_none_is_said_out_loud(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    chosen = ["tests/unit/test_far.py", "tests/unit/test_order.py", "tests/unit/test_doc.py"]
    monkeypatch.setenv("KESTREL2_TESTS", " ".join(chosen))
    steps = [s for part in (1, 2) for s in check.share([check.UNIT_DIR], part, 2)]
    ran = [a for _, command in steps for a in command if a.startswith("tests/")]
    assert sorted(ran) == sorted(chosen)
    monkeypatch.setenv("KESTREL2_TESTS", "none")
    assert check.share([check.UNIT_DIR], 1, 1) == []
    monkeypatch.setenv("GITHUB_BASE_REF", "main")
    monkeypatch.setattr(check, "changed", lambda *_: ["docs/lanes/money.md"])
    capsys.readouterr()
    assert check.main(["--plan"]) == 0
    said = capsys.readouterr().out.splitlines()
    assert "tests=none" in said
    machines = json.loads(next(x for x in said if x.startswith("machines=")).partition("=")[2])
    assert [m["shard"] for m in machines if m["step"] == "unit"] == ["1/1"]


@pytest.mark.usefixtures("desk")
def test_a_run_of_a_choice_never_passes_for_mains_measured_seconds(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A docs landing runs a few readers: their seconds alone would weigh every later share."""
    out = tmp_path / "seconds.json"
    given = tmp_path / "given"
    given.mkdir()
    (given / "main.json").write_text('{"test_far.py": 9.0}', encoding="utf-8")
    case = '<s><testcase classname="tests.unit.test_doc" name="test_a" time="3"/></s>'
    Path(f"{out}.xml").write_text(case, encoding="utf-8")
    monkeypatch.setenv("KESTREL2_SECONDS_OUT", str(out))
    monkeypatch.setenv("KESTREL2_WEIGHTS", str(given))
    monkeypatch.setenv("KESTREL2_GREEN", "abc")
    for told, kept in (("tests/unit/test_doc.py", {"test_far.py": 9.0}), ("whole", None)):
        monkeypatch.setenv("KESTREL2_TESTS", told)
        check._keep_seconds("1/1", [("unit", 0, 1.0)])
        assert json.loads(out.read_text(encoding="utf-8")) == (kept or {"test_doc.py": 3.0})


def test_a_file_run_in_part_is_not_kept_as_passed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One named test of a heavy file passed: the file's other tests were not run."""
    _small_desk(tmp_path, monkeypatch)
    report = tmp_path / "r.xml"
    report.write_text(
        '<s><testcase classname="tests.unit.test_apart" name="test_a"/></s>', encoding="utf-8"
    )
    name = "tests/unit/test_apart.py"
    assert name in check.keep(report, {})
    assert name not in check.keep(report, {}, {name})
