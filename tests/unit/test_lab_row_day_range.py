"""g625's page in our form: a close near the day's low in a rising share fund, held three days."""

from datetime import date, timedelta
from decimal import Decimal

from desk.store import Bar
from lab import card_rows
from lab.block_own import own_parts
from lab.block_own_day_range import DAY_RANGE_BLOCKS

FUNDS = {"g625-SPY": "SPY", "g625-QQQ": "QQQ", "g625-IWM": "IWM"}  #: each row and its fund
Shape = tuple[str, str, str]  #: a day's open, high and low, each as far from its close
CALM: Shape = ("0", "1", "-1")  #: closed in the middle of a range of 2
LOW: Shape = ("0", "1.61", "-0.39")  #: closed at 0.195 of the same range: the buy
EDGE: Shape = ("0", "1.6", "-0.4")  #: closed at 0.2 of it
HIGH: Shape = ("0", "0.39", "-1.61")  #: closed at 0.805 of it: the sale
TOP: Shape = ("0", "0.4", "-1.6")  #: closed at 0.8 of it
FLAT: Shape = ("0", "0", "0")  #: a day with no range
WIDE: Shape = ("0", "15", "-15")


def _fell(by: str) -> Shape:
    """A day closed so far under its own open, in the middle of a wide range."""
    return by, "10", "-10"


def _held(name: str, shapes: dict[int, Shape], step: str = "0.1") -> list[int]:
    """The days, the first being 1, after whose closes the row is in; each close a step on from
    the last, each day calm but those told."""
    bars = []
    for n in range(1, 213):
        close = 100 + Decimal(step) * n
        opened, high, low = (close + Decimal(part) for part in shapes.get(n, CALM))
        bars.append(Bar(date(2018, 1, 1) + timedelta(n), opened, high, low, close, 1000))
    wants = card_rows.one(name).asked([bars], tuple(bar.day for bar in bars))[:, 0].tolist()
    assert set(wants) <= {0.0, 1.0}
    return [n for n, share in enumerate(wants, 1) if share]


def test_a_close_near_the_days_low_is_bought_and_sold_near_a_high_or_on_the_third_day() -> None:
    """Each case of the page: the buy, both sales, the average, the stop and the next buy."""
    names = {path.stem for path in card_rows.CARDS.glob("*.toml")}
    assert FUNDS.keys() <= names, f"pages with no row: {sorted(FUNDS.keys() - names)}"
    assert DAY_RANGE_BLOCKS.items() <= own_parts().items(), "its parts never joined the one list"
    for name, fund in FUNDS.items():
        row = card_rows.one(name)
        assert (row.lines, row.reads, row.fill) == ((fund,), (fund,), "next_open")
        assert _held(name, {}) == []
        assert _held(name, {202: LOW}) == [202, 203, 204]
        assert _held(name, {202: EDGE}) == []
        assert _held(name, {202: FLAT}) == []
        assert _held(name, {202: LOW, 204: HIGH}) == [202, 203]
        assert _held(name, {202: LOW, 203: FLAT, 204: TOP}) == [202, 203, 204]
        assert _held(name, {202: LOW}, "-0.1") == []
        assert _held(name, {199: LOW}) == []
        assert _held(name, {200: LOW}) == [200, 201, 202]
        assert _held(name, {202: LOW, 205: LOW}) == [202, 203, 204]
        assert _held(name, {202: LOW, 203: LOW, 206: LOW}) == [202, 203, 204, 206, 207, 208]
        assert _held(name, {188: WIDE, 202: LOW, 203: _fell("3.9")}) == [202, 203, 204]
        assert _held(name, {188: WIDE, 202: LOW, 203: _fell("4.1")}) == [202]
        assert _held(name, {189: WIDE, 202: LOW, 203: _fell("7.9")}) == [202, 203, 204]
        assert _held(name, {189: WIDE, 202: LOW, 203: _fell("8.1")}) == [202]
