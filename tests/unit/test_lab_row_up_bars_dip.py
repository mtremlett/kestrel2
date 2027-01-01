"""T4-129's page: more up days than down of the last ten, bought on a close under three days ago."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows
from lab.block_own import own_parts
from lab.block_own_up_bars import UP_BARS_BLOCKS

FUNDS = {"T4-129-SPY": "SPY", "T4-129-QQQ": "QQQ", "T4-129-GLD": "GLD"}  #: each row and its fund


def _held(name: str, closes: list[float], first: float = 100) -> list[int]:
    """The days, the first being 1, after whose closes the row is in; each opens at the close
    before, the first at `first`; weekdays from a Monday."""
    prices = [Decimal(str(price)) for price in (first, *closes)]
    bars = [
        Bar(
            date(2018, 1, 8) + timedelta(n // 5 * 7 + n % 5),
            before,
            max(before, close),
            min(before, close),
            close,
            1000,
        )
        for n, (before, close) in enumerate(zip(prices, prices[1:], strict=False))
    ]
    wants = card_rows.one(name).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def test_a_dip_under_three_days_ago_among_mostly_up_days_is_bought_and_sold_five_on() -> None:
    """The page's case at the row's own ten, three and five, and each number's near miss."""
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert FUNDS.keys() <= names, f"pages with no row: {sorted(FUNDS.keys() - names)}"
    assert UP_BARS_BLOCKS.keys() <= own_parts().keys(), "the walk finds no buy or sale of its own"
    up = [101.0 + n for n in range(9)]  #: nine up days, day 7 closed at 107
    dip = [*up, 106.5]
    after = [106.6, 106.7, 106.8, 106.9, 107, 107.1, 107.2]
    for name, fund in FUNDS.items():
        row = card_rows.one(name)
        assert (row.lines, row.fill) == ((fund,), "next_open")
        # in after day 10; entry day 11 counts 0, so the close of day 16 sells
        assert _held(name, [*dip, *after]) == [10, 11, 12, 13, 14, 15]
        # under the close three days before, not two or four, and not only level with it
        assert _held(name, [*up, 107]) == []
        assert _held(name, [*up, 107.5]) == []
        assert _held(name, [*up, 106.99]) == [10]
        # ten days are needed, and a day closed where it opened is neither up nor down
        assert _held(name, [*up[1:], 106.5], 101) == []
        #: 4 up, 4 down, 2 neither
        level: list[float] = [101, 102, 103, 104, 104, 104, 103, 102, 101, 100.5]
        assert _held(name, level) == []
        #: 5 up, 4 down, 1 neither
        more: list[float] = [101, 102, 103, 104, 105, 105, 104, 103, 102, 101]
        assert _held(name, more) == [10]
        # the other way about while held sells at once: 4 up, 6 down, over three days before
        turn: list[float] = [101, 102, 103, 104, 105, 106, 105, 104, 103, 102]
        assert _held(name, [*turn, 101, 100, 102.5]) == [10, 11, 12]
        # that sale's own ten days and three: 4 up, 5 down, 1 neither, 100 over 99 but under 101
        sold: list[float] = [101, 103, 101, 102, 101, 101, 102, 100, 99, 101, 98, 100]
        assert _held(name, sold) == [10, 11]
        # a buy that stands again on the day of the sale is not taken that day
        again: list[float] = [108, 109, 110, 111, 112, 106]
        assert _held(name, [*dip, *again]) == [10, 11, 12, 13, 14, 15]
