"""The market rung asked of each real strategy on the board."""

import pytest
from test_lab_judge_board import Built, _given, built  # noqa: F401 - the one board, built once

from lab import judge
from lab import judge_board as jb


def test_the_board_asks_what_is_left_of_each_strategy_after_the_market(
    built: Built,  # noqa: F811
) -> None:
    #: "strong" is one strong fund simply held: well past the shares, but past its own share of that
    #: fund it has nothing but its costs, so less than nothing is left
    assert "market no (left 2.0)" in built.rows["strong"]
    assert "market no (left 2.0)" in built.rows["chance"]
    assert "market no (left 2.0)" in built.rows["idle"]


@pytest.mark.parametrize("rung", jb.BOARD_RUNGS, ids=lambda rung: rung.name)
def test_each_rung_the_board_asks_is_right_on_every_market_planted_for_it(rung: judge.Rung) -> None:
    """The real proof `_up` keeps, a rung a test: hidden in one board's setup, the lot ran one after
    another for 185 to 265 s, and only the market rung's was read (RB-393)."""
    assert jb._stands(rung), f"the {rung.name} rung is wrong on a market planted for it"
