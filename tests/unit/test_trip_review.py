"""A closed paper trade's review line: the worst and best it stood at while held (RB-795)."""

from datetime import date
from decimal import Decimal

from test_lab_rung import FREE

from desk.book_fills import RoundTrip
from desk.broker import Fill
from desk.store_parts import Bar


def _bar(day: int, low: str, high: str) -> Bar:
    return Bar(date(2026, 12, day), Decimal(high), Decimal(high), Decimal(low), Decimal(low), 1000)


def test_a_closed_trip_names_its_worst_and_best_while_held() -> None:
    from desk.trip_review import review

    buy = Fill("b1", "20261221-r-VUSA", "VUSA", 10, Decimal(100), date(2026, 12, 21))
    sell = Fill("s1", "a-sale", "VUSA", -10, Decimal(104), date(2026, 12, 23))
    trip = RoundTrip(buy, sell, Decimal(40), FREE, Decimal(40))
    bars = (
        _bar(18, "50", "200"),
        _bar(21, "97", "101"),
        _bar(22, "95", "103"),
        _bar(23, "99", "106"),
    )
    said = review(trip, bars)
    assert said is not None
    assert (said.worst, said.best) == (Decimal(95), Decimal(106))
    assert review(trip, (_bar(18, "50", "200"), _bar(24, "1", "9"))) is None
