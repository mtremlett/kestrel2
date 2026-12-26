"""A single share's buy and stop filled inside the day from its bar."""

from datetime import date
from decimal import Decimal

from desk.store import Bar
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
