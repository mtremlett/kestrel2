"""RB-1145: nothing is asked or read to him on a trade over five minutes old (his 29 Dec)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, time, timedelta
from pathlib import Path

import test_t212_watch as life

from desk.lines import Line
from desk.spans import Timed
from desk.t212_readings import Priced, Reader


def _read(at: datetime, traded: int) -> Reader:
    """Every span rising; the last trade that many minutes before the look, then one minute
    that carries the price and no dealing."""
    dealt = life._minutes(at - timedelta(minutes=traded - 2))  #: it ends two minutes before
    price = dealt[-1].close
    held = Timed("1m", at - timedelta(minutes=1), price, price, price, price, 0)

    def read(_line: Line, span: str) -> Sequence[Priced]:
        return [*dealt, held] if span == "1m" else life._bars(range(100, 130))

    return read


def test_no_reading_is_sent_on_a_stale_price_and_the_next_fresh_look_tells_it_once(
    tmp_path: Path,
) -> None:
    """A calm holding, its stop agreed, whose RSI and CCI stay past their lines all along."""
    phone = life.Phone(tmp_path / "orders")
    calm = life._client(10, 100, 97, 10)
    phone.look(calm, time(9))
    said = {}
    for late, traded in ((0, 6), (5, 5), (10, 6), (15, 5)):
        at = life.AT + timedelta(minutes=late)
        said[late] = phone.look(calm, at.time(), _read(at, traded))
    assert said[0] == [], f"told on a trade six minutes old: {said[0]}"
    assert any("RSI" in words for words in said[5]), f"the fresh look tells no RSI: {said[5]}"
    assert not any("STALE" in words for words in said[5])
    assert said[10] == [], f"told on a trade six minutes old: {said[10]}"
    assert said[15] == [], f"a reading that still holds is told again: {said[15]}"


def test_a_last_trade_six_minutes_old_gives_no_order_and_no_reading_and_one_of_five_gives_both(
    tmp_path: Path,
) -> None:
    """A holding under its stop, its RSI past its line; then the morning's table of it."""
    phone = life.Phone(tmp_path / "orders")
    phone.look(life._client(10, 100, 97, 10), time(9))
    under = life._client(10, 90, None)
    said = phone.look(under, time(10), _read(life.AT, 6))
    assert said == [], f"told on a trade six minutes old: {said}"
    fresh = phone.look(under, time(10, 5), _read(life.AT + timedelta(minutes=5), 5))
    assert fresh[0].startswith("T212 TST £90.00: SELL ALL")
    assert any("RSI" in words for words in fresh[1:])
    assert not any("LATE" in words or "STALE" in words for words in fresh)

    half = life.AT - timedelta(minutes=30)
    (table,) = life.Phone(tmp_path / "table").look(under, half.time(), _read(half, 6))
    assert table.startswith("T212 TABLE morning")
    assert "STALE" in table and "09:24" in table, f"no stale word or last trade: {table}"
    assert "SELL" not in table and "SET STOP" not in table
