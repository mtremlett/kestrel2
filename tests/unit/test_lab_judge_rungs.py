"""The new ladder's rung files: each rung lives in a file of its own and is asked in its place."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from lab import judge, judge_final, judge_rung
from lab import judge_board as jb
from lab.judge_rung import Answer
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
    """Span, costs, luck, years, survival, stress, alive, walk, command and chance rungs are read
    from their own files, in their places, and the judge asks exactly them; a rung planted in a
    new file is found, placed and owned with no older file read for it; two files in one place
    are refused by name."""
    shipped = judge_rung.discover()
    assert [p.rung.name for p in shipped] == [
        "span",
        "costs",
        "luck",
        "years",
        "survival",
        "stress",
        "alive",
        "walk",
        "command",
        "chance",
        "market",
    ]
    assert tuple(p.rung for p in shipped) == judge.WRITTEN
    assert judge_rung.columns(shipped)["luck"] == judge.DOOR_COLUMNS["luck"]
    assert judge_rung.owners(shipped).items() <= judge.OWNER.items()

    package = tmp_path / "toypkg"
    package.mkdir()
    (package / "__init__.py").write_text("")
    for place in (-1, 99):
        (package / f"judge_rung_toy{abs(place)}.py").write_text(TOY.format(place=place))
    monkeypatch.syspath_prepend(str(tmp_path))
    planted = judge_rung.discover("toypkg")
    got = judge_rung.ordered((*shipped, *planted))
    assert [p.rung.name for p in got] == ["toy-1", *(p.rung.name for p in shipped), "toy99"]
    assert judge_rung.columns(got)["toy99"][1]["toy-world"].rate == 0.9
    assert judge_rung.owners(got)["toy-world"] == "toy99"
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


def test_the_door_asks_the_walk_rung_in_its_place_on_its_own_markets() -> None:
    """The walk rung is given by its file in a place of its own and asked by the door beside the
    other rungs, its mark and its two frozen answers unchanged and the market it owns still its own;
    it is read apart no more, and the door's own check reads it on its own markets of settings."""
    placed = {p.rung.name: p for p in judge_rung.discover()}
    assert "walk" in placed, "the walk rung is not in a place of its own"
    assert [r.name for r in judge.WRITTEN].count("walk") == 1
    assert "walk" not in [s.name for s in judge_rung.sides()]
    marks, answers = judge.DOOR_COLUMNS["walk"]
    assert marks == (("mark", 3.16),)
    assert sorted(answers.values()) == sorted([Answer(False, 0.99, 200), Answer(True, 0.2, 200)])
    assert judge.OWNER["early"] == "walk"
    few = (marks, {k: a._replace(markets=3) for k, a in answers.items()})
    unread = [f for f in judge.faults(placed["walk"].rung, few) if "no usable answer" in f]
    assert not unread, unread
    assert placed["walk"].rung in judge.standing(judge.WRITTEN, {"walk": few})


def test_the_door_asks_the_market_rung_in_its_place_on_its_own_markets() -> None:
    """The market rung is given by its file in a place of its own and asked by the door beside the
    other rungs, its mark and its eleven frozen answers unchanged and the ride still its own; the
    yardstick is read apart no more, and the door's own check reads it on its strategy markets."""
    placed = {p.rung.name: p for p in judge_rung.discover()}
    assert "market" in placed, "the market rung is not in a place of its own"
    assert [r.name for r in judge.WRITTEN].count("market") == 1
    assert not {"market", "yardstick"} & {s.name for s in judge_rung.sides()}
    assert "yardstick" not in judge.DOOR_COLUMNS
    marks, answers = judge.DOOR_COLUMNS["market"]
    assert marks == (("left", 2.0),)
    assert sorted(answers.values()) == sorted(
        [Answer(False, 0.95, 200)] * 8 + [Answer(True, 0.7, 200)] * 3
    )
    assert judge.OWNER["ride"] == "market"
    few = (marks, {k: a._replace(markets=3) for k, a in answers.items()})
    unread = [f for f in judge.faults(placed["market"].rung, few) if "no usable answer" in f]
    assert not unread, unread


def test_every_rung_the_board_asks_has_its_mark_on_file_and_a_planted_edge_gets_a_final_verdict(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """No owning rung is left unasked, a planted edge gets one final answer from every placed rung,
    and each rung's mark, the crash rung's too, is on file, so one moved is refused by name."""
    asked = {r.name for r in jb.BOARD_RUNGS}
    assert set(judge.OWNER.values()) <= asked, "a planted market's owning rung is never asked"
    row = judge.row("edge", jb.BOARD_RUNGS, jb.BOARD_RUNGS, lambda _r: True)
    assert "0 rungs still to come; passes every rung" in row
    said = judge_final.through(judge.market(1, Plant(1.0)), judge.WRITTEN, 1)
    assert set(said) == {r.name for r in judge.WRITTEN}
    got = judge_final.final(said, said)
    assert got.refused == tuple(n for n in said if not said[n].passed)
    for name, file in jb.filed().items():
        assert {rung for rung, _ in file.marks} == asked, f"{name}: a rung's mark is not on file"
    jb.agree(jb.filed(), jb.live())
    for moved in jb.BOARD_RUNGS:
        marks = tuple((k, v + 0.05) for k, v in moved.marks)
        others = tuple(r._replace(marks=marks) if r is moved else r for r in jb.BOARD_RUNGS)
        with monkeypatch.context() as patch:
            patch.setattr(jb, "BOARD_RUNGS", others)
            with pytest.raises(jb.Refused, match=f"{moved.name} mark"):
                jb.agree(jb.filed(), jb.live())
