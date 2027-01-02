"""The Turtles' second system in our form: the 55-day breakout, sold at 20 days or by two N."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows
from lab.block_own import own_parts
from lab.block_own_turtle import TURTLE_BLOCKS

Shape = tuple[float, float, float, float]  #: open, high, low, close

FUNDS = {"T4-2-SPY": "SPY", "T4-2-GLD": "GLD", "T4-2-TLT": "TLT"}  #: each row and its one fund


def _held(name: str, shapes: list[Shape]) -> list[int]:
    """The days, the first being 1, after whose closes the row is in; weekdays from a Monday."""
    bars = [
        Bar(date(2018, 1, 8) + timedelta(n // 5 * 7 + n % 5), o, high, low, close, 1000)
        for n, shape in enumerate(shapes)
        for o, high, low, close in [[Decimal(str(price)) for price in shape]]
    ]
    wants = card_rows.one(name).asked([bars], tuple(bar.day for bar in bars))[:, 0]
    return [n for n, want in enumerate(wants, 1) if want]


def _near(close: float) -> Shape:
    """A day opened at its close, its high and low a point from it."""
    return (close, close + 1, close - 1, close)


def _with(days: list[Shape], day: int, shape: Shape) -> list[Shape]:
    """The same days with this one, the first being 1, in place of its own."""
    return [*days[: day - 1], shape, *days[day:]]


def test_the_turtle_rows_buy_a_55_day_high_and_sell_at_20_days_or_two_n() -> None:
    """The page's rule on finished bars, each number pinned by a day that just does and does not."""
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert FUNDS.keys() <= names, f"pages with no row: {sorted(FUNDS.keys() - names)}"
    assert TURTLE_BLOCKS.items() <= own_parts().items()
    level, over = [_near(100)] * 56, (100, 101.01, 99.5, 100.5)
    rise = [_near(100 + n) for n in range(56)]  #: the first 55 days' N is 2, day 55's high is 155
    wide = _with(rise, 30, (129, 130, 108, 129))  #: a range of 22 on day 30: N is 2.27739 at day 55
    for name, fund in FUNDS.items():
        row = card_rows.one(name)
        assert (row.lines, row.fill) == ((fund,), "next_open")
        # the high of the 55 days before, today's own left out, beaten and not only met
        assert _held(name, [*level, over]) == [57]
        assert _held(name, [*level, _near(100)]) == []
        assert _held(name, [*level[:54], over]) == []
        assert _held(name, [*level[:55], over]) == [56]
        assert _held(name, _with([*level, (100, 102, 99.5, 100.5)], 2, _near(104))) == []
        assert _held(name, _with([*level, (100, 102, 99.5, 100.5)], 1, _near(104))) == [57]
        # sold on a low under the 20 days' before, and not on one that meets it
        assert _held(name, [*level, over, _near(100), (100, 101, 98.99, 100)]) == [57, 58]
        dip, low = (100, 101, 98, 100), (100, 101, 98.5, 100)
        assert _held(name, [*_with(level, 37, dip), over, low]) == [57]
        assert _held(name, [*_with(level, 38, dip), over, low]) == [57, 58]
        # two N under the high it beat, N as it stood the day before and smoothed over 20 days
        assert _held(name, [*rise, (155, 156, 151.01, 155)]) == [56, 57]
        assert _held(name, [*rise, (155, 156, 151, 155)]) == [56]
        assert _held(name, [*wide, (155, 156, 150.45, 155)]) == [56, 57]
        assert _held(name, [*wide, (155, 156, 150.44, 155)]) == [56]
        jump = _with(rise, 56, (155, 166, 154, 155))  #: the day bought on is no part of that N
        assert _held(name, [*jump, (155, 156, 151, 155)]) == [56]
        # from the open where that is over the level; never moved while held
        gap = _with(rise, 56, (160, 161, 159, 160))
        assert _held(name, [*gap, (160, 161, 156.01, 160)]) == [56, 57]
        assert _held(name, [*gap, (160, 161, 156, 160)]) == [56]
        later = [*rise, *(_near(156 + n) for n in range(5))]
        assert _held(name, [*later, (160, 161, 151.01, 160)]) == [*range(56, 63)]
        # after a loss the next new high is bought, no breakout skipped
        lost = [*rise, (155, 156, 151, 155)]
        assert _held(name, [*lost, _near(155), (155, 157.01, 154, 156)]) == [56, 59]
