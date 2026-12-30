"""The strategy board reads a London fund's prices with dividends through the London rule."""

from collections.abc import Sequence
from datetime import date
from decimal import Decimal

import numpy as np
import pytest

from desk.lines import POUND, Line
from desk.store import Bar
from lab import card_board


def test_the_board_reads_a_london_fund_through_the_london_rule() -> None:
    """VUAG pays nothing: its traded prices answer, in pounds as held. VHYG pays and none are
    kept: it waits."""
    one, day = Decimal(100), date(2024, 12, 2)
    traded = [Bar(day, one, one, one, one, 1000)]
    rate = Decimal("1.25")

    def door(line: Line) -> Sequence[Bar]:
        if line == POUND:
            return [Bar(day, rate, rate, rate, rate, 0)]
        raise ValueError(f"{line.symbol}: never held")

    door.traded = lambda _: traded  # type: ignore[attr-defined]
    assert list(card_board._bars(door, "VUAG", True)) == traded
    assert card_board._listed("VUAG").venue == "LSE"
    grid = np.array([[10000]])
    assert (
        card_board._in_pounds((grid, grid), ["VUAG"], [date(2024, 12, 3)], door, "LSE")[0] == 10000
    )
    with pytest.raises(card_board.Waits, match="word"):
        card_board._bars(door, "VHYG", True)
