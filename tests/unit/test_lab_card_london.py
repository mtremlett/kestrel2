"""A London fund's prices with dividends: its traded ones when its issuer says it pays nothing."""

from collections.abc import Sequence
from datetime import date
from decimal import Decimal

import pytest

from desk.lines import TAG, Line
from desk.store import Bar


def _bar(close: str) -> Bar:
    price = Decimal(close)
    return Bar(date(2025, 1, 2), price, price, price, price, 1)


class Door:
    """A made-up store: traded prices for every fund, kept dividend prices for one."""

    def __call__(self, line: Line) -> Sequence[Bar]:
        if line.symbol != "VUSA" + TAG:
            raise ValueError(f"never held daily bars for {line.symbol} on LSE")
        return [_bar("90")]

    def traded(self, line: Line) -> Sequence[Bar]:
        return [_bar("100" if line.symbol else "0")]


def test_a_london_fund_that_pays_nothing_is_answered_on_its_traded_prices() -> None:
    """Paying nothing, the traded prices; paying and kept, the kept ones; neither, refused."""
    from lab import card_london

    for fund in ("VUAG", "SGLN"):
        assert list(card_london.bars(fund, Door())) == [_bar("100")]
    assert list(card_london.bars("VUSA", Door())) == [_bar("90")]
    with pytest.raises(ValueError, match="EQQQ.*no word of its dividends"):
        card_london.bars("EQQQ", Door())
    with pytest.raises(ValueError, match="VUAG.*traded prices are not held"):
        card_london.bars("VUAG", lambda _: [_bar("90")])  # a door with no traded prices
    with pytest.raises(ValueError, match="SPY is no London fund"):
        card_london.bars("SPY", Door())
