"""A single share's buy and stop filled inside the day from its bar."""

from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal

import pytest

from desk.store import Bar
from lab import share_exits
from lab.share_exits import entry_day, sold_at

D = Decimal


def _bar(o: str, h: str, lo: str, c: str) -> Bar:
    return Bar(date(2024, 3, 1), D(o), D(h), D(lo), D(c), 1000)


def test_a_share_stop_sells_at_a_gap_open_or_at_the_stop_a_two_sided_day_takes_the_stop_and_a_wide_trade_is_skipped(  # noqa: E501 - the check is named by the card
) -> None:
    """Gap under the stop sells at the open, a dip at the stop; a two-sided day takes the stop."""
    assert sold_at(_bar("95", "96", "94", "95"), D(97)) == D(95)
    assert sold_at(_bar("100", "101", "96", "99"), D(97)) == D(97)
    assert sold_at(_bar("100", "101", "97", "99"), D(97)) == D(97)
    assert sold_at(_bar("100", "101", "98", "99"), D(97)) is None
    assert entry_day(_bar("100", "105", "95", "99"), D(104), D(97), D("0.08")) == (D(104), D(97))
    assert entry_day(_bar("106", "108", "105", "107"), D(104), D(97), D("0.08")) == (D(106), None)
    assert entry_day(_bar("100", "105", "95", "99"), D(104), D(97), D("0.05")) == (None, None)
    assert entry_day(_bar("100", "103", "99", "101"), D(104), D(97), D("0.08")) == (None, None)
    assert entry_day(_bar("100", "104", "99", "101"), D(104), D(97), D("0.08")) == (D(104), None)


SIX = [
    ("99", "100", "98", "99"),
    ("100", "101", "99", "100"),
    ("101", "102", "100", "101"),
    ("102", "104", "100", "103"),
    ("103", "106", "102", "103.5"),
    ("101", "101.5", "99", "100"),
]


def _days(rows: Sequence[tuple[str, str, str, str]]) -> list[Bar]:
    first = date(2024, 3, 4)
    return [
        Bar(first + timedelta(k), D(o), D(h), D(lo), D(c), 1000)
        for k, (o, h, lo, c) in enumerate(rows)
    ]


def test_a_share_is_bought_the_day_after_its_breakout_and_sold_at_that_days_low(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Bar 4 closes over the three highs before it: bar 5 buys at bar 4's high, 104, its stop
    bar 4's low, 100, which bar 6 trades down to; too wide a stop skips it; no last bar, open."""
    bars = _days(SIX)

    def told(got: list[share_exits.Trade]) -> list[tuple[object, ...]]:
        return [(t.bought_on, t.bought, t.stop, t.sold_on, t.sold) for t in got]

    one = (bars[4].day, D(104), D(100), bars[5].day, D(100))
    assert told(share_exits.trades(bars, 3, D("0.08"))) == [one]
    assert share_exits.trades(bars, 3, D("0.03")) == []
    assert told(share_exits.trades(bars[:-1], 3, D("0.08"))) == [(*one[:3], None, None)]

    wick = [*SIX]
    wick[4] = ("103", "106", "99", "103.5")
    same = share_exits.trades(_days(wick), 3, D("0.08"))
    assert [(t.bought_on, t.sold_on, t.sold) for t in same] == [(bars[4].day, bars[4].day, D(100))]

    def door(symbol: str) -> Sequence[Bar]:
        if symbol != "ZZZ":
            raise ValueError(f"{symbol} is not held")
        return bars

    assert share_exits.main(["ZZZ", "3", "0.08"], door) == 0
    said = capsys.readouterr().out
    assert all(str(part) in said for part in one), said
    assert "a share that still trades today, no answer" in said, said
    assert share_exits.main(["QQQQ", "3", "0.08"], door) == 1
    assert "QQQQ" in capsys.readouterr().out
