"""A closed paper trade's review line: the worst and best it stood at while held (RB-795)."""

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

from desk import book, running_reviews
from desk.broker import Fill
from desk.lines import LINES
from desk.store_parts import Bar


def _bar(day: int, low: str, high: str) -> Bar:
    return Bar(date(2026, 12, day), Decimal(high), Decimal(high), Decimal(low), Decimal(low), 1000)


def test_a_closed_trip_names_its_worst_and_best_while_held(tmp_path: Path) -> None:
    line = next(x for x in LINES if x.symbol == "IITU")
    buy = Fill("b.01", "20261221-r-IITU", "IITU", 10, Decimal(100), date(2026, 12, 21))
    sell = Fill("s.01", "20261223-r-IITU-sale", "IITU", -11, Decimal(104), date(2026, 12, 23))
    test = Fill("z.01", "20261221-zoo_r-IITU", "IITU", 1, Decimal(100), date(2026, 12, 21))
    book._record(tmp_path, [buy, test, sell])

    def told(*bars: Bar) -> list[str]:
        post = Mock(return_value=1)
        desk = Mock(root=tmp_path, held=Mock(return_value=({line: bars}, ())))
        running_reviews.closed_review(desk, datetime(2026, 12, 23, 21, tzinfo=UTC), post)
        return [str(c.args[0]) for c in post.call_args_list]

    outside = (_bar(18, "50", "200"), _bar(24, "1", "9"))
    assert told(*outside) == [], "no bar of the days held: not known, never a number"
    said = told(*outside, _bar(21, "97", "101"), _bar(22, "95", "103"), _bar(23, "99", "106"))
    assert len(said) == 2 and all("lowest 95, highest 106;" in s for s in said), said  #: each side
