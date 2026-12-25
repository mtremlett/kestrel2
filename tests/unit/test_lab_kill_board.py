"""The kill board's fall line: written from the strategy's own backtest, before its first trade."""

from __future__ import annotations

from datetime import date

import pytest

from lab import kill_board


def test_a_paper_fall_past_one_and_a_half_times_its_backtests_deepest_is_named_and_one_short_of_it_is_not(  # noqa: E501 - the box's named check
) -> None:
    """A backtest falling from 120 to 90 at worst (a quarter) writes a line at 37.5 per cent."""
    on = date(2026, 12, 25)
    deaths = kill_board.written([10_000, 12_000, 9_000, 13_000, 11_700], on)
    assert deaths.fall == pytest.approx(0.375)
    assert deaths.written == on
    assert kill_board.broken(deaths, [10_000, 11_000, 7_040]) == ""  # 36 per cent
    said = kill_board.broken(deaths, [10_000, 11_000, 6_820])  # 38 per cent
    assert "38.0%" in said and "37.5%" in said and "25.0%" in said
    with pytest.raises(ValueError, match="never fell"):
        kill_board.written([10_000, 10_500, 11_000], on)
