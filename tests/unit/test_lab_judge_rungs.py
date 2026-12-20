"""The new ladder's rung files: each rung lives in a file of its own and is asked in its place."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from lab import judge, judge_final, judge_rung
from lab.worlds import Plant

TOY = """
from lab.judge_rung import Answer, Placed, Rung

def placed():
    return Placed(
    {place},
    Rung("toy{place}", (("k", 1.0),), lambda world, marks: True),
    {{"toy-world": Answer(True, 0.9, 10)}},
    {{"toy-world": "toy{place}"}},
)
"""


def test_a_rung_in_a_new_file_is_asked_in_its_place_with_no_older_file_changed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Span, costs, luck, years, survival, stress, alive and chance rungs are read from their own
    files, in their places, and the judge asks exactly them; a rung planted in a new file is found,
    placed and owned with no older file read for it; two files in one place are refused by name."""
    shipped = judge_rung.discover()
    assert [p.rung.name for p in shipped] == [
        "span",
        "costs",
        "luck",
        "years",
        "survival",
        "stress",
        "alive",
        "chance",
    ]
    assert tuple(p.rung for p in shipped) == judge.WRITTEN
    assert judge_rung.columns(shipped)["luck"] == judge.DOOR_COLUMNS["luck"]
    assert judge_rung.owners(shipped).items() <= judge.OWNER.items()

    package = tmp_path / "toypkg"
    package.mkdir()
    (package / "__init__.py").write_text("")
    for place in (-1, 9):
        (package / f"judge_rung_toy{abs(place)}.py").write_text(TOY.format(place=place))
    monkeypatch.syspath_prepend(str(tmp_path))
    planted = judge_rung.discover("toypkg")
    got = judge_rung.ordered((*shipped, *planted))
    assert [p.rung.name for p in got] == ["toy-1", *(p.rung.name for p in shipped), "toy9"]
    assert judge_rung.columns(got)["toy9"][1]["toy-world"].rate == 0.9
    assert judge_rung.owners(got)["toy-world"] == "toy9"
    assert judge_rung.discover() == shipped, "the shipped rungs are the same with it planted"
    with pytest.raises(ValueError, match="share a place"):
        judge_rung.ordered((*shipped, shipped[0]))
    sys.modules.pop("toypkg", None)


def test_the_judges_own_file_names_no_rung() -> None:
    """The judge's own file names no rung, its marks or its markets: every rung it asks, and every
    market only one owns, comes from that rung's file; the walk rung is read apart."""
    text = Path(judge.__file__).read_text()
    rungs = [p.rung.name for p in judge_rung.discover()] + [s.name for s in judge_rung.sides()]
    assert {"costs", "luck", "years", "walk"} <= set(rungs)
    own = [w for p in judge_rung.discover() for w in p.owns] + list(judge_rung.probes())
    for word in (*rungs, *own, "costs-3", "judge_rung_", "judge_years", "judge_walk"):
        assert f'"{word}"' not in text and f"{word}." not in text, word
    assert {"dead", "early", "copies"} <= judge.OWNER.keys() and "years" in judge.DOOR_COLUMNS


def test_the_door_asks_the_years_and_survival_rungs_of_a_strategy() -> None:
    """Years and survival are placed rungs the door asks, read apart no more; the years answer
    keeps its weak warning; no rung is named twice; the final answer reads all four rungs."""
    placed = [p.rung.name for p in judge_rung.discover()]
    assert {"years", "survival"} <= set(placed)
    assert not {"years", "survival"} & {s.name for s in judge_rung.sides()}
    names = [r.name for r in judge.WRITTEN]
    assert len(names) == len(set(names))
    row = judge.row("edge", judge.WRITTEN, judge.WRITTEN, lambda _r: True)
    assert "years yes" in row and "weak" in row and "survival yes" in row
    said = judge_final.through(judge.market(1, Plant(1.0)), judge.WRITTEN, 1)
    assert {"costs", "luck", "years", "survival"} <= set(said)
    assert said["survival"].size is not None
