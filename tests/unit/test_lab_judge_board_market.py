"""The market rung asked of each real strategy on the board."""

from test_lab_judge_board import Built, built  # noqa: F401 - the one board, built once


def test_the_board_asks_what_is_left_of_each_strategy_after_the_market(
    built: Built,  # noqa: F811
) -> None:
    assert "market yes (left 2.0)" in built.rows["strong"]
    assert "market no (left 2.0)" in built.rows["chance"]
    assert "market no (left 2.0)" in built.rows["idle"]
