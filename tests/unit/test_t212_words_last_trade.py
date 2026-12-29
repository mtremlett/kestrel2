"""RB-1145: no order is worked from a trade over five minutes old (his 29 Dec)."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from desk.lines import Line
from desk.spans import Timed
from desk.store import Bar
from desk.t212_one import Seen, decide
from desk.t212_track import Holding, Plan
from desk.t212_words import aged, message, row

D = Decimal
LINE = Line("TST", "LSE", "GBP", 3)
AT = datetime(2026, 12, 21, 9, 0, tzinfo=UTC)


def _bar(minutes_ago: int, volume: int) -> Timed:
    return Timed("1m", AT - timedelta(minutes=minutes_ago), *(D(96),) * 4, volume)


def test_a_last_trade_six_minutes_old_is_stale_with_no_order_and_one_of_five_is_fresh() -> None:
    """Ten shares bought at 100, their price 96 under the agreed stop of 97."""
    held = Holding("X", "TST", D(10), D(100), date(2026, 12, 1), "GBP")
    last = Bar(AT.date(), *(D(100),) * 4, 1)
    tps = (D(104), D(108), D(112))
    plan = Plan(held, last, D(2), D(97), D(4), tps, 0, D(0), D(0), D(97))
    one = decide(Seen(AT, AT.date(), held, D(96), ((D(97), D(10)),), plan), None)

    fresh = aged(LINE, [_bar(5, 100), _bar(1, 0)], AT)
    assert fresh == ("", "Price 5 min old.")
    assert "SELL" in message(one, fresh) and "SELL" in row(one, fresh)
    assert not any(word in message(one, fresh) for word in ("STALE", "LATE"))

    for bars, says in (
        ([_bar(6, 100), _bar(1, 0)], "08:54 UK, 6 min ago."),
        ([_bar(1, 0)], "not known"),
        ([], "not known"),
        ([_bar(720, 5)], "12 h 0 min ago."),
    ):
        old = aged(LINE, bars, AT)
        for said in (message(one, old), row(one, old)):
            assert "STALE" in said and says in said, said
            assert not any(word in said for word in ("SELL", "SET STOP", "LATE")), said
    assert aged(LINE, [_bar(1, 5)], AT + timedelta(hours=12))[1].endswith("; the market is shut.")
    assert aged(None, [_bar(-1, 5)], AT) == ("", "Price 0 min old.")
