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
    """VUAG pays nothing: its traded prices answer, in pounds. VHYG has no word: it waits."""
    day, one = date(2024, 12, 2), Decimal("1.25")
    traded = [Bar(day, one, one, one, one, 1000)]

    class Door:
        """Holds the pound and each fund's traded prices, none with dividends in."""

        def __call__(self, line: Line) -> Sequence[Bar]:
            if line == POUND:
                return traded
            raise ValueError(f"{line.symbol}: never held")

        def traded(self, _: Line) -> Sequence[Bar]:
            return traded

    assert list(card_board._bars(Door(), "VUAG", True)) == traded
    assert card_board._listed("VUAG").venue == card_board._home("VUAG") == "LSE"
    with pytest.raises(card_board.Waits, match="VHYG.*word"):
        card_board._bars(Door(), "VHYG", True)
    hundred = np.array([[100]]), np.array([[100]])
    closes, _ = card_board._in_pounds(hundred, ["VUAG"], [date(2024, 12, 3)], Door(), "LSE")
    assert closes.tolist() == [[100]]  #: already in pounds: no dollar rate laid on it
