"""A buy sized on a live price more than two of its bars old is refused by name, by the round
itself (NORTH_STAR T8; root-blocker row 789): the price's age reaches the one gate."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from test_reports import IITU
from test_running import _desk

from desk import book, day, halt, rounds, venues
from desk.bars import Five, writing
from desk.broker import Pretend
from desk.halt import Blocker
from desk.store import Bar
from desk.strategy import Action, Decision

EVE, TODAY = venues.sessions("LSE", date(2026, 11, 9), date(2026, 11, 17))[-2:]
FIVE = timedelta(minutes=5)


def _lived(root: Path, now: datetime, ended: datetime | None) -> Pretend:
    """London's round at now, one rule buying IITU, whose newest five-minute bar ended then; None:
    the store holds no bar of it."""
    forty = Decimal(40)
    days = venues.sessions("LSE", date(2026, 9, 1), TODAY)
    bars = [Bar(on, forty, forty + 1, forty - 1, forty, 10**7) for on in days]
    hot = root.parent / f"{root.name}-live.db"
    with writing(hot) as store:
        if ended:
            store.five(IITU, [Five(ended - FIVE, forty, forty, forty, forty, 1)])
    broker = Pretend({IITU: bars}, {})
    broker.open(TODAY)
    desk = _desk(root, IITU=[b for b in bars if b.day < TODAY])[0]
    rounds._round(replace(desk, hot=hot), broker, "LSE", now)  # type: ignore[arg-type]
    return broker


def test_a_buy_whose_live_price_is_over_two_bars_old_is_refused_by_name_and_a_fresh_one_goes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    buy = Decision("rsi2_pullback", "IITU", EVE, Action.BUY)
    monkeypatch.setattr(day, "_decide", lambda *_: (buy,))
    now, name = venues.hours("LSE", TODAY).open + timedelta(hours=1), f"{EVE:%Y%m%d}-rsi2_pullback"

    for case, ended in (("fresh", now - 2 * FIVE), ("none", None)):
        root = tmp_path / case
        assert _lived(root, now, ended).submitted() == (f"{name}-IITU",), case
        assert book.positions(root)["IITU"] > 0, case

    old = tmp_path / "old"
    sent = _lived(old, now, now - 5 * FIVE).submitted()
    assert sent == (), f"a buy went on a price 25 minutes old: {sent}"
    why = [b.reason for b in halt.morning(old, TODAY)[Blocker.GATE] if b.order_id == f"{name}-IITU"]
    assert why and "the price of IITU is 25 min old" in why[0], why
