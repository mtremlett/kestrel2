"""A London fund that pays no dividend is judged on its traded prices."""

from collections.abc import Sequence
from datetime import date
from decimal import Decimal

import pytest

from desk.lines import Line
from desk.store import Bar
from lab import card_board


class Door:
    """Made-up traded days of two London funds, and no dividend form of either."""

    def __call__(self, line: Line) -> Sequence[Bar]:
        raise ValueError(f"{line.symbol} is not held")

    def traded(self, line: Line) -> Sequence[Bar]:
        assert line.symbol == "SGLN"
        price = Decimal(50)
        return [Bar(date(2002, 1, day), price, price, price, price, 1000) for day in (2, 3, 4)]


def test_a_london_gold_fund_that_pays_nothing_is_judged_on_its_traded_prices() -> None:
    door = Door()
    assert [bar.close for bar in card_board._bars(door, "SGLN", True)] == [Decimal(50)] * 3
    with pytest.raises(card_board.Waits, match="VUSA with its dividends in"):
        card_board._bars(door, "VUSA", True)
