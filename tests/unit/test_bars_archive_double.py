"""The writer refuses the free archive's day that stands about double both its neighbours."""

from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from desk import bars
from desk.lines import held
from desk.store import Bar

QYLD = held("US", "QYLD")
DAYS = (date(2014, 3, 6), date(2014, 3, 7), date(2014, 3, 10))


def _bar(day: date, close: str) -> Bar:
    price = Decimal(close)
    return Bar(day, price, price, price, price, 1000)


@pytest.mark.parametrize(
    ("after", "offered", "source", "leverage", "stands"),
    [
        ("12.02", "25.92", bars.Source.ARCHIVE, 1, "12.03"),
        ("12.02", "6.60", bars.Source.ARCHIVE, 1, "12.03"),  # the same below them
        ("12.02", "12.50", bars.Source.ARCHIVE, 1, "12.50"),  # an ordinary day
        ("24.00", "25.92", bars.Source.ARCHIVE, 1, "25.92"),  # a move that stays
        ("12.02", "25.92", bars.Source.ARCHIVE, 2, "25.92"),  # a geared line
        ("12.02", "25.92", bars.Source.IBKR, 1, "25.92"),  # the broker's own price
    ],
)
def test_an_archive_day_about_double_both_its_neighbours_is_not_kept(
    tmp_path: Path, after: str, offered: str, source: bars.Source, leverage: int, stands: str
) -> None:
    store, line = tmp_path / bars.LIVE, replace(QYLD, leverage=leverage)
    old = [_bar(day, close) for day, close in zip(DAYS, ("12.04", "12.03", after), strict=True)]
    with bars.writing(store, bars.Source.STOOQ_DAILY) as opened:
        opened.days(line, old)
    with bars.writing(store, source) as opened:
        opened.daily(line, [_bar(DAYS[1], offered)])
    assert bars.daily(store, line)[1].close == Decimal(stands)
