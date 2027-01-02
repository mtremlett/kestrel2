"""A buy of the desk's own that does not say how old its price is, is refused by name; each of the
desk's buyers says it (RB-789)."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from test_day_send_untold import GIVEN
from test_rounds_stale_price import EVE, FIVE, TODAY, _lived
from test_running import _desk

from desk import bar_rounds, book, day, day_send, halt, intraday, rounds, venues
from desk.broker import Pretend
from desk.halt import Blocker
from desk.lines import YARDSTICK
from desk.orders import Order, Settings
from desk.rollup import Candle
from desk.store import Bar
from desk.strategy import Action, Decision

SAID, SESSION = "how old its price is", timedelta(days=1)
LATE = timedelta(seconds=90)


class _Flip:
    span = intraday.Span.FIVE_MINUTES


def _handed(root: Path, name: str, age: timedelta | None) -> tuple[book.Sent, tuple[str, ...]]:
    """A buy by the day's one send with every other input given; what reached the broker."""
    fifty, top, low = map(Decimal, (50, 51, 49))
    broker = Pretend({YARDSTICK: (Bar(TODAY, fifty, top, low, top, 10**7),)}, {})
    broker.open(TODAY)
    order_id, stop = f"{EVE:%Y%m%d}-{name}-VUAG", Decimal(45)
    order = Order(order_id, YARDSTICK, 10, fifty, Decimal(1), stop, session=TODAY)
    order = replace(order, aged=(age, FIVE) if age is not None else None)
    root.mkdir()
    sent = day_send._send(root, broker, order, Settings(Decimal(10_000)), None, **GIVEN)
    return sent, broker.submitted()


def _intraday(root: Path, monkeypatch: pytest.MonkeyPatch, now: datetime) -> None:
    """One intraday rule's buy of VUAG, judged LATE after its five-minute bar ended at `now`."""
    forty = Decimal(40)
    bar = Candle(now - FIVE, forty, forty, forty, forty, 10**7, "ibkr")
    flat = [b for b in _desk(root)[0].held(TODAY)[0][YARDSTICK] if b.day < TODAY]
    desk = _desk(root, VUAG=flat)[0]
    broker = Pretend({YARDSTICK: [*flat, Bar(TODAY, forty, forty, forty, forty, 10**7)]}, {})
    broker.open(TODAY)
    wanted = intraday.IntradayDecision("flip", "VUAG", bar.start, Action.BUY)
    monkeypatch.setattr(bar_rounds, "_latest", lambda *_: {"VUAG": [bar]})
    monkeypatch.setattr(bar_rounds, "QUOTED", {"VUAG"})
    monkeypatch.setattr(intraday, "today", lambda *_: [wanted])
    bar_rounds._rule_round(desk, broker, "LSE", now, "flip", _Flip, [], now + LATE)  # type: ignore[arg-type]


def test_book_refuses_the_desks_buy_whose_price_age_is_not_given_and_every_buyer_gives_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ages, real = list[object](), book.send

    def send(*args: Any, **named: Any) -> book.Sent:
        ages.append(getattr(args[2], "aged", None))
        return real(*args, **named)

    monkeypatch.setattr(book, "send", send)
    untold, reached = _handed(tmp_path / "untold", "rsi2", None)
    assert reached == (), f"a buy went though nothing said {SAID}: {untold}"
    assert untold.blocker is Blocker.GATE and SAID in str(untold.reason), untold
    assert f"{EVE:%Y%m%d}-rsi2-VUAG" in str(untold.reason), untold
    assert _handed(tmp_path / "told", "rsi2", FIVE)[0].filled == 10
    for name in ("zoo_x", "inc_x"):
        untold, reached = _handed(tmp_path / name, name, None)
        assert reached == () and SAID in str(untold.reason), f"{name} went untold: {untold}"

    buy = Decision("rsi2_pullback", "IITU", EVE, Action.BUY)
    monkeypatch.setattr(day, "_decide", lambda *_: (buy,))
    now, name = venues.hours("LSE", TODAY).open + timedelta(hours=1), f"{EVE:%Y%m%d}-rsi2_pullback"
    ages.clear()
    assert _lived(tmp_path / "close", now, None).submitted() == (f"{name}-IITU",)
    assert ages == [(timedelta(0), SESSION)], f"a buy sized on its last close says so: {ages}"

    live = rounds._live
    monkeypatch.setattr(rounds, "_live", lambda *a: (live(*a)[0], {}))  #: the price, not its age
    assert _lived(tmp_path / "lost", now, now - FIVE).submitted() == ()
    listed = halt.morning(tmp_path / "lost", TODAY)[Blocker.GATE]
    assert [SAID in b.reason for b in listed if b.order_id == f"{name}-IITU"] == [True], listed

    ages.clear()
    _intraday(tmp_path / "five", monkeypatch, now)
    assert ages == [(LATE, FIVE)], f"an intraday buy says its bar's age: {ages}"
