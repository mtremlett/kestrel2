"""The day's own round refuses the buy that would take every five-times fund held together past
5% of the pot (his 22 Dec ruling, root-blocker row 789): the program that sends, not the gate."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from test_balanced import quiet

from desk import book, day, venues
from desk.broker import Pretend
from desk.halt import Blocker
from desk.lines import TRADED, Line
from desk.orders import Order, Settings
from desk.store import Bar
from desk.strategy import Action, Decision

HELD = next(line for line in TRADED if line.leverage == 5)
NEW = Line("F5", "LSE", "GBP", 5)
DAYS = venues.sessions("LSE", date(2025, 1, 2), date(2025, 11, 11))
FRI, MON, TUE = DAYS[-3:]
ROOM = Settings(Decimal(10_000))  #: 5% of it is 500 pounds, and one five-times fund's own 2% is 200


def _bars(beat: int) -> list[Bar]:
    """A calm fund in a clear rise, from 4 pounds to about 5, each line to a beat of its own."""
    made, tick = list[Bar](), Decimal("0.05")
    for n, on in enumerate(DAYS):
        close = Decimal(4) + Decimal("0.005") * n + Decimal("0.03") * (n // beat % 2)
        made.append(Bar(on, close, close + tick, close - tick, close, 10**7))
    return made


def _round(root: Path, shares: int) -> tuple[Pretend, book.Sent]:
    """Tuesday's round, the desk holding that many shares of one five-times fund at about 5 pounds,
    one rule buying the other."""
    root.mkdir()
    prices = {HELD: _bars(1), NEW: _bars(2)}
    broker = Pretend(prices, {})
    broker.open(MON)
    first = Order(
        f"{FRI:%Y%m%d}-rsi2_pullback-{HELD.symbol}",
        HELD,
        shares,
        Decimal(5),
        Decimal(1),
        Decimal("4.5"),
        session=FRI,
    )
    assert book.send(root, broker, first, Settings(Decimal(100_000))).filled == shares
    broker.open(TUE)
    quiet(root, TUE)
    saved = {line: [b for b in bars if b.day < TUE] for line, bars in prices.items()}
    (sent,) = day.trade(root, saved, broker, ROOM, TUE, {"GBP": Decimal(1)})
    return broker, sent


def test_the_days_round_refuses_a_buy_taking_the_five_times_funds_past_five_per_cent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    buy = Decision("ema_cross", NEW.symbol, MON, Action.BUY)
    monkeypatch.setattr(day, "_decide", lambda *_: (buy,))
    broker, sent = _round(tmp_path / "under", 20)  #: 100 pounds held, under 200 more
    assert sent.filled > 0 and sent.order_id in broker.submitted(), sent
    broker, sent = _round(tmp_path / "over", 90)  #: 450 pounds held
    assert (sent.filled, sent.blocker) == (0, Blocker.GATE), f"bought past the 5%: {sent}"
    assert "five-times lines would hold" in str(sent.reason), sent.reason
    assert sent.order_id not in broker.submitted(), "it reached the broker"
