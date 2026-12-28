"""The judge's frozen rates are judged on every market they were fixed on."""

import ast
from pathlib import Path

import pytest
from books_once import books_once

from lab import judge, judge_rung_survival, judge_rung_walk
from lab.worlds import make, settings_market


def _body(name: str, path: str = __file__) -> str:
    tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    return next(
        ast.unparse(node)
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef) and node.name == name
    )


def test_the_frozen_rates_are_judged_on_every_market_they_were_fixed_on() -> None:
    """The sizing, survival and walk rates each loop over the full count they were fixed on."""
    sized = _body(
        "test_the_size_named_keeps_the_fall_inside_the_limit_ten_years_on",
        "tests/unit/test_lab_judge.py",
    )
    assert "range(200)" in sized and "broke <= 30" in sized, "the sizing rate: 30 of 200"
    survival = _body("test_each_survival_kind_lives_ten_years_on_its_twenty_markets")
    assert "range(2000, 2020)" in survival and "n >= 16" in survival, "survival: 16 of 20"
    walk = _body("test_each_walk_kind_is_judged_on_every_market_of_its_column")
    assert "range(a.markets)" in walk, "the walk rate was fixed on every market of its column"


@pytest.mark.parametrize("kind", ["none", "stretch"])
def test_each_walk_kind_is_judged_on_every_market_of_its_column(
    kind: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The walk's frozen rate for one planted kind, over every market its column was fixed on."""
    marks, column = judge.DOOR_COLUMNS["walk"]
    a = column[f"settings-{kind}"]  #: its markets by their names in the walk rung's own place
    markets = [settings_market(s, kind) for s in range(a.markets)]
    books_once(monkeypatch)
    passed = sum(judge_rung_walk.fitted(m, dict(marks)) for m in markets)
    right = passed if a.passes else a.markets - passed
    assert right >= a.rate * a.markets, (kind, passed)


def test_each_survival_kind_lives_ten_years_on_its_twenty_markets() -> None:
    """A kind the survival column passes lives in 16 of 20 markets, one it refuses in none."""
    for kind, answer in judge.DOOR_COLUMNS["survival"][1].items():
        plant = judge_rung_survival.SURVIVAL[kind]
        n = sum(judge_rung_survival.survives(make(s, plant), s) for s in range(2000, 2020))
        assert (n >= 16) is answer.passes and (n == 0) is not answer.passes, kind
