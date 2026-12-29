"""An order is worked only from a trade five minutes old or less (RB-1145, his 29 Dec)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, time, timedelta
from pathlib import Path

import test_t212_watch as life

from desk.lines import Line
from desk.spans import Timed
from desk.t212_watch import Priced, Reader


def _read(at: datetime, traded: int) -> Reader:
    """Every span rising, the last trade `traded` minutes before the look, and after it one
    minute that carries the price and no dealing."""
    #: life._minutes ends two minutes before the moment it is given
    dealt = life._minutes(at - timedelta(minutes=traded - 2))
    price = dealt[-1].close
    held = Timed("1m", at - timedelta(minutes=1), price, price, price, price, 0)

    def read(_line: Line, span: str) -> Sequence[Priced]:
        return [*dealt, held] if span == "1m" else life._bars(range(100, 130))

    return read


def test_a_last_trade_six_minutes_old_gives_no_order_and_no_reading_and_one_of_five_gives_both(
    tmp_path: Path,
) -> None:
    phone = life.Phone(tmp_path / "orders")
    phone.look(life._client(10, 100, 97, 10), time(9))  #: calm, its stop agreed
    under = life._client(10, 90, None)  #: under its stop
    said = phone.look(under, time(10), _read(life.AT, 6))
    assert said == [], f"told on a trade six minutes old: {said}"
    fresh = phone.look(under, time(10, 5), _read(life.AT + timedelta(minutes=5), 5))
    assert fresh[0].startswith("T212 TST £90.00: SELL ALL")
    assert any("RSI" in words for words in fresh[1:])
    assert not any("LATE" in words or "STALE" in words for words in fresh)

    for minute, traded in ((10, 6), (15, 5)):  #: told once: a stale look between forgets nothing
        at = life.AT + timedelta(minutes=minute)
        later = phone.look(under, at.time(), _read(at, traded))
        assert not any("RSI" in words for words in later), later

    half = life.AT - timedelta(minutes=30)
    (table,) = life.Phone(tmp_path / "table").look(under, half.time(), _read(half, 6))
    assert table.startswith("T212 TABLE morning")
    assert "STALE" in table and "09:24" in table, f"no stale word or last trade: {table}"
    assert "SELL" not in table and "SET STOP" not in table
