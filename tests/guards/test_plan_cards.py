"""THE PLAN HAS ONE READER (his 22 Dec: "have cards always available"). A card may live in a file
of its own, docs/cards/<lane>/, which lab/plan_cards.py puts in its place in the plan. A module
that opens docs/PLAN.md itself would miss every such card in silence, so none may."""

from __future__ import annotations

import ast
import json
import re
import subprocess
from pathlib import Path

import pytest

from lab.plan_cards import files, pieces, render, strays
from lab.progress import boxes

ROOT = Path(__file__).resolve().parents[2]
READER = "lab/plan_cards.py"
#: a string that is the plan's path or its name, as every way of opening it must hold one
NAMED = re.compile(r"(?:\S*[:/])?PLAN(?:\.md)?")
#: the places that name the plan and read no box from it: a function or constant, never a file
MAY = {
    "check.py": {"changed_tests"},  # a changed path is compared with it
    "lab/ladder_preflight.py": {"main"},  # the default path, handed to the reader
    "tests/guards/test_guards.py": {"ALLOWED_DOCS"},  # the fixed document set
    "tests/guards/test_lanes.py": {"LEDGERS"},  # the files no lane writes
    "tests/guards/test_plan_cards.py": {
        "_names_the_plan",  # this scan's own word for it
        "test_each_card_file_is_one_box_of_its_lane",  # the index the cards are held to
    },
    "tests/guards/test_ratchets.py": {
        "BIG_DOCS",  # the file's own size, under its ceiling
        "test_the_plans_prose_remainders_never_rise",  # a diff's paths
    },
    "tests/guards/test_waits.py": {"test_a_wait_on_him_names_his_hard_line"},  # a message's word
    "tests/guards/test_workflow.py": {  # changed paths handed to the check; a scratch plan
        "test_a_change_to_a_module_the_world_is_lived_on_runs_the_lived_world",
        "test_a_changed_doc_runs_every_unit_test_that_reads_it",
        "test_a_plan_only_pull_request_runs_every_reader_of_the_plan_and_only_those_unit_tests",
        "test_only_a_change_of_docs_alone_is_plan_only",
    },
    "tests/unit/test_check.py": {  # a changed path handed to the check
        "test_a_changed_data_file_runs_every_unit_test_on_a_pull_request"
    },
    "tests/unit/test_lab_plan_cards.py": {  # scratch plans, and the reader held to the file
        "_plant",
        "test_a_card_file_under_a_lane_marker_is_read_as_a_box_of_that_lane",
        "test_with_no_card_file_the_plan_is_docs_plan_md_byte_for_byte",
    },
    "tests/unit/test_progress.py": {  # a scratch plan, written
        "test_the_window_reads_main_at_its_start_and_its_end"
    },
}


def _names_the_plan(source: str) -> set[str]:
    """The top-level places (a function, or a constant) of a Python source that name the plan's
    file: a string that is its path or name, in a path, a `git show` or a loop alike, or the
    reader's own PLAN. A name bound to the path is caught where it is bound."""
    found = set()
    for top in ast.parse(source).body:
        target = top.targets[0] if isinstance(top, ast.Assign) else getattr(top, "target", None)
        place = getattr(top, "name", "") or getattr(target, "id", f"line {top.lineno}")
        for node in ast.walk(top):
            text = node.value if isinstance(node, ast.Constant) else ""
            took = node.names if isinstance(node, ast.ImportFrom) else []
            if (
                (isinstance(text, str) and NAMED.fullmatch(text))
                or (isinstance(node, ast.Attribute) and node.attr == "PLAN")
                or any(alias.name == "PLAN" for alias in took)
            ):
                found.add(place)
    return found


def test_no_module_reads_the_plan_but_through_render() -> None:
    listed = subprocess.run(  # noqa: S603
        ["git", "ls-files", "-co", "--exclude-standard", "*.py"],  # noqa: S607
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    sources = {
        path: (ROOT / path).read_text(encoding="utf-8")
        for path in listed
        if path != READER and (ROOT / path).is_file()
    }
    named = {path: places for path, s in sources.items() if (places := _names_the_plan(s))}
    new = {path: more for path, places in named.items() if (more := places - MAY.get(path, set()))}
    assert not new, (
        f"docs/PLAN.md named outside its reader: {new}. Opened there, a card in docs/cards is "
        f"missed: read `rendered(root)` or `rendered_at(repo, ref)` of {READER}"
    )
    assert named == MAY, "a place listed in MAY names the plan no more: take it off"


def _faults(index: str, cards: dict[str, str], cap: int) -> dict[str, str]:
    """Each file of docs/cards that is not one box of its own lane's book, named by its id."""
    wrong = dict.fromkeys(strays(index, cards), "no card, or its lane has no one marker")
    lanes = {b.key: b.lane.lower() for b in boxes(render(index, cards))}
    for path in cards.keys() - wrong.keys():
        lane, name = path.split("/")[2], path.rpartition("/")[2].split("-", 1)[1][:-3]
        if len(pieces(cards[path])) != 1 or lanes.get(f"id:{name}") != lane:
            wrong[path] = f"not one box {name} in the book of the {lane} lane"
        elif len(cards[path].encode()) > cap:
            wrong[path] = f"over {cap} bytes (BUDGET.json max_bytes_per_card)"
    return wrong


def test_each_card_file_is_one_box_of_its_lane() -> None:
    """THE CARD CHECK (O637). A reader leaves a stray file out and goes on, so the kill round never
    stops for one; it stops here instead, by name. The total of the cards has no cap (his words,
    docs/DECISIONS.md); one card has."""
    plan = ROOT / "docs" / "PLAN.md"
    cap = int(json.loads((ROOT / "BUDGET.json").read_text(encoding="utf-8"))["max_bytes_per_card"])
    assert _faults(plan.read_text(encoding="utf-8"), files(plan), cap) == {}
    ignored = ["git", "check-ignore", "--no-index", "docs/cards/data/1-x.md"]
    ignored += ["data/x.md", "docs/cards/data/x.db"]
    said = subprocess.run(ignored, cwd=ROOT, capture_output=True, text=True, check=False).stdout  # noqa: S603
    assert said.split() == ignored[-2:], "git keeps the DATA lane's cards, never the market data"
    book = "### The data lane's book\n<!-- cards: data -->\n### The grid lane's book\n"
    good, box = "docs/cards/data/1-data-x.md", "- [x] X\n      {id: data-x; files: a.py}\n"
    planted = {
        good: box,
        "docs/cards/README.md": "",
        "docs/cards/data/2-data-y.md": box,
        "docs/cards/data/3-data-z.md": box.replace("data-x", "data-z") + "more\n",
        "docs/cards/grid/1-grid-a.md": box.replace("data-x", "grid-a"),
    }
    assert set(_faults(book, planted, 99)) == set(planted) - {good}
    assert set(_faults(book, {good: box}, 9)) == {good}
    astray = "### The grid lane's book\n<!-- cards: data -->\n"
    assert set(_faults(astray, {good: box}, 99)) == {good}


@pytest.mark.parametrize(
    ("source", "caught"),
    [
        ('(ROOT / "docs" / "PLAN.md").read_text(encoding="utf-8")', True),
        ('PATH = ROOT / "docs" / "PLAN.md"\ntext = PATH.read_text()', True),
        ('p = "docs/PLAN.md"\nwith open(p) as f:\n    f.read()', True),
        ('_git("show", f"{base}:docs/PLAN.md")', True),
        ('[_git("show", f"{at}:docs/{d}.md") for d in ("DECISIONS", "PLAN")]', True),
        ('[(docs / f"{d}.md").read_text() for d in ("DECISIONS", "PLAN")]', True),
        ("(root / plan_cards.PLAN).read_bytes()", True),
        ("from lab.plan_cards import PLAN as P\nopen(P)", True),
        ('(ROOT / "docs" / "STATUS.md").read_text()', False),
        ('"""Read from docs/PLAN.md, a box at a time."""', False),
        ("rendered(ROOT)", False),
    ],
)
def test_a_planted_direct_read_is_caught(source: str, caught: bool) -> None:
    assert bool(_names_the_plan(source)) is caught
