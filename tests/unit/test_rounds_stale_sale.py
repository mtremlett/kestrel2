"""A sale on a live price over two of its bars old is sent all the same, and the operator is told
of it by name with the age, whichever seller sent it (NORTH_STAR T8; root-blocker row 888)."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from test_reports import IITU
from test_running import _desk

from desk import bar_rounds, book, day, intraday, rounds, running_notes, venues
from desk.bars import Five, writing
from desk.broker import Pretend
from desk.orders import Order, Sale, Settings
from desk.rollup import Candle
from desk.store import Bar
from desk.strategy import Action, Decision

BOUGHT, EVE, TODAY = venues.sessions("LSE", date(2026, 11, 9), date(2026, 11, 17))[-3:]
FIVE, FORTY = timedelta(minutes=5), Decimal(40)
NOW = venues.hours("LSE", TODAY).open + timedelta(hours=1)
OLD, FRESH = NOW - 5 * FIVE, NOW - 2 * FIVE
WORDS = "the price of IITU is 25 min old"
#: each seller: the strategy holding the line, and what its shares cost
RULE, TICKET, THIRD = ("rsi2_pullback", 40), ("inc_board dual momentum", 40), ("ema_9_21", 35)


class _Flip:
    span = intraday.Span.FIVE_MINUTES


def _told(
    home: Path, holder: tuple[str, int], ended: datetime, *, intra: bool = False
) -> tuple[int, str]:
    """The shares one round of London's sold of a line its seller holds, whose newest five-minute
    bar ended then, and every word the round put on the operator's record."""
    root, hot, (name, paid) = home / "desk", home / "live.db", holder
    days = venues.sessions("LSE", date(2026, 9, 1), TODAY)
    bars = [Bar(on, FORTY, FORTY + 1, FORTY - 1, FORTY, 10**7) for on in days]
    cost = Decimal(paid)
    then = [replace(b, open=cost, low=cost - 1, close=cost) if b.day == BOUGHT else b for b in bars]
    broker = Pretend({IITU: then}, {})
    desk = replace(_desk(root, IITU=[b for b in then if b.day < TODAY])[0], hot=hot)
    with writing(hot) as store:
        store.five(IITU, [Five(ended - FIVE, FORTY, FORTY, FORTY, FORTY, 1)])
    broker.open(BOUGHT)
    buy = Order(f"{BOUGHT:%Y%m%d}-{name}-IITU", IITU, 9, cost, Decimal(1), cost - 4, session=BOUGHT)
    book.send(root, broker, buy, Settings(Decimal(10_000)))
    broker.open(TODAY)
    had = book.positions(root)["IITU"]
    if intra:
        bar_rounds._intraday(desk, broker, "LSE", NOW, [])  # type: ignore[arg-type]
    else:
        rounds._round(desk, broker, "LSE", NOW)  # type: ignore[arg-type]
    said = "\n".join(f"{n.what}: {n.words}" for n in running_notes.notes(root))
    return had - book.positions(root).get("IITU", 0), said


def test_rounds_tell_a_sale_that_went_on_a_stale_price_with_its_age_whoever_sells(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for module in (rounds, bar_rounds):
        monkeypatch.setattr(module, "TRADED", (IITU,))  #: the line whose thirds the stop pass sells
    sell = Decision("rsi2_pullback", "IITU", EVE, Action.SELL)
    monkeypatch.setattr(day, "_decide", lambda *_: (sell,))
    sold, said = _told(tmp_path / "fresh", RULE, FRESH)
    assert sold == 9 and "min old" not in said, said
    sold, said = _told(tmp_path / "rule", RULE, OLD)
    assert sold == 9, f"a sale was held for its price: {said}"
    assert said.count(WORDS) == 1, f"a rule's sale on a price 25 min old, not told once: {said}"

    with monkeypatch.context() as broken:  #: the round fails once its sale has gone
        broken.setattr(rounds, "_four", lambda *_: 1 / 0)
        with pytest.raises(ZeroDivisionError):
            _told(tmp_path / "failed", RULE, OLD)
    kept = running_notes.notes(tmp_path / "failed" / "desk")
    assert any(WORDS in n.words for n in kept), "a sale before the round failed was not told"
    with monkeypatch.context() as broken:  #: the telling itself fails: the sale and round stand
        broken.setattr(bar_rounds, "_live", lambda *_: date.fromisoformat("no store"))
        sold, said = _told(tmp_path / "untold", RULE, OLD)
    assert sold == 9 and "-rsi2_pullback-IITU: ValueError" in said, said
    assert "today's orders: " in said, said

    monkeypatch.setattr(day, "_decide", lambda *_: ())
    for case, holder, shares in (("ticket", TICKET, 9), ("third", THIRD, 3)):
        sold, said = _told(tmp_path / case, holder, OLD)
        assert sold == shares, f"{case}: a sale was held for its price: {said}"
        assert WORDS in said, f"{case}: a sale on a price 25 minutes old was not told: {said}"

    bar = Candle(OLD - FIVE, FORTY, FORTY, FORTY, FORTY, 10**7, "ibkr")
    wanted = intraday.IntradayDecision("flip", "IITU", bar.start, Action.SELL)
    monkeypatch.setattr(bar_rounds, "_rules", lambda *_: {"flip": _Flip})
    monkeypatch.setattr(bar_rounds, "_latest", lambda *_: {"IITU": [bar]})
    monkeypatch.setattr(bar_rounds, "_lines", lambda *_: {"IITU": IITU})
    monkeypatch.setattr(intraday, "today", lambda *_: [wanted])
    sold, said = _told(tmp_path / "intraday", ("flip", 40), OLD, intra=True)
    assert sold == 9, f"intraday: a sale was held for its price: {said}"
    assert WORDS in said, f"intraday: a sale on a price 25 minutes old was not told: {said}"


def test_a_stale_sale_is_told_once_a_day_and_the_zoos_under_its_own_name(tmp_path: Path) -> None:
    desk = replace(_desk(tmp_path / "desk", IITU=[])[0], hot=tmp_path / "live.db")
    with writing(desk.hot) as store:
        store.five(IITU, [Five(OLD - FIVE, FORTY, FORTY, FORTY, FORTY, 1)])
    ids = [f"20261116-{name}-IITU" for name in ("rsi2_pullback", "zoo_flip")]
    for _ in range(2):
        placed = list[book.Sent]()
        with bar_rounds.stale_told(desk, NOW, placed):
            placed += [book.Sent(i, 9, None, sale=Sale(i, IITU, 9)) for i in ids]
    said = [n.what for n in running_notes.notes(desk.root)]
    assert said == [f"stale-sale {ids[0]}", f"zoo counts stale-sale {ids[1]}"]
