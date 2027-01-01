"""A judged strategy's ticket gives the gate every input the desk's own buy gives, and one with an
input missing is refused by name (root-blocker row 789)."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

import pytest
from test_balanced import quiet
from test_day_send_untold import AGE, GIVEN, NAMED
from test_running import _desk

from desk import book, day, day_send, halt, incubation, rounds, tickets, venues
from desk.bars import Five, writing
from desk.broker import Pretend
from desk.command import PREFLIGHTS
from desk.halt import Blocker
from desk.lines import LINES, Line
from desk.orders import Order, Settings
from desk.store import Bar

EVE, TODAY = venues.sessions("LSE", date(2026, 11, 9), date(2026, 11, 17))[-2:]
FIVE, ONE_DAY = timedelta(minutes=5), timedelta(days=1)
VUSA, VUAG, ISF = (next(x for x in LINES if x.symbol == s) for s in ("VUSA", "VUAG", "ISF"))
ANSWER = {"strategy": "dual-momentum", "verdict": "passed"}
NAME = f"{EVE:%Y%m%d}-inc_board dual momentum-VUSA"


def _hand(root: Path) -> None:
    """The night's files: one judged strategy's ticket wants VUSA; this morning's check is READY."""
    board = root.parent / tickets.BOARD_KEPT
    board.parent.mkdir(exist_ok=True)
    board.write_text(json.dumps(ANSWER) + "\n", encoding="utf-8")
    row = {"strategy": "dual-momentum", "tier": "passed", "symbols": ["VUSA"], "answer": ANSWER}
    words = json.dumps({"day": EVE.isoformat(), "tickets": [row | {"judged": tickets.DOLLARS}]})
    (root / tickets.TICKETS_ON).write_text(words, encoding="utf-8")
    ready = f"PREFLIGHT {TODAY:%a %d %b}: READY. words.\n"
    (root / PREFLIGHTS).write_text(ready, encoding="utf-8")


def _bars(swings: bool) -> list[Bar]:
    """Daily bars near forty pounds: flat, or swinging up and down a little as they climb."""
    out = []
    for n, on in enumerate(venues.sessions("LSE", date(2026, 9, 1), TODAY)):
        p = Decimal(40) + (Decimal(n) / 50 + Decimal(n * n % 7) / 10 if swings else 0)
        out.append(Bar(on, p, p + 1, p - 1, p, 10**7))
    return out


def _lived(
    home: Path, side: str, held: Line, shares: int, swings: bool = False, live: bool = True
) -> tuple[tuple[str, ...], list[str], list[Order]]:
    """London's round an hour in with the ticket handed and shares of another line held by a side:
    the day's orders that reached the broker, the ticket's refusal and the buys as placed."""
    root = home / "desk"
    desk = _desk(root)[0]
    bars = {ISF: _bars(False), VUSA: _bars(swings), held: _bars(swings)}
    saved = {x: [b for b in series if b.day < TODAY] for x, series in bars.items()}
    hot, now = home / "live.db", venues.hours("LSE", TODAY).open + timedelta(hours=1)
    close = saved[VUSA][-1].close
    with writing(hot) as store:
        if live:
            store.five(VUSA, [Five(now - 2 * FIVE, close, close, close, close, 1)])
    desk = replace(desk, hot=hot, held=Mock(return_value=(saved, set())))
    broker = Pretend(bars, {})
    broker.open(EVE)
    name = f"{EVE - ONE_DAY:%Y%m%d}-{side}-{held.symbol}"
    had = Order(name, held, shares, close, Decimal(1), close - 9, session=EVE)
    book.send(root, broker, had, Settings(Decimal(234_000)))
    assert book.positions(root) == {held.symbol: shares}, "the planted holding"
    before, placed, place = broker.submitted(), list[Order](), broker.place

    def kept(order: Order) -> object:
        placed.append(order)
        return place(order)

    broker.place = kept  # type: ignore[assignment, method-assign]
    broker.open(TODAY)
    quiet(root, TODAY)
    _hand(root)
    rounds._round(desk, broker, "LSE", now)  # type: ignore[arg-type]
    listed = halt.morning(root, TODAY).get(Blocker.GATE, ())
    why = [b.reason for b in listed if b.order_id == NAME]
    return tuple(i for i in broker.submitted() if i not in before), why, placed


def test_tickets_buy_gives_the_gate_every_input_and_one_without_is_refused_by_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(day, "_decide", lambda *_: ())  #: the desk's own rules decide nothing here

    #: 2,000 pounds of the S&P 500 held: with the ticket's forty, past 40% of the desk's 4,750
    went, why, _ = _lived(tmp_path / "market", "rsi2_pullback", VUAG, 50)
    assert went == (), "a ticket's buy went past the one-market cap, which was never asked"
    assert why and "S&P 500 exposure, over 40% of the capital of 4750" in why[0], why

    #: 400 held: within the desk's 1,900, though far over 40% of a ticket's own 250 pounds
    went, why, placed = _lived(tmp_path / "within", "rsi2_pullback", VUAG, 10)
    assert went == (NAME,), why
    assert placed[0].aged == (FIVE, FIVE), "its live price's own age"

    #: a line held on the tickets' own side of the book that moves day by day as VUSA does
    went, why, _ = _lived(tmp_path / "moves", "inc_rsi2_pullback", ISF, 1, swings=True)
    assert went == (), "a ticket's buy went though it moves as a line held does"
    assert why and "VUSA is correlated 1.00 with held ISF" in why[0], why

    #: no live price yet at the open: a lawful buy on the last close, its age the close's own
    went, why, placed = _lived(tmp_path / "close", "rsi2_pullback", VUAG, 10, live=False)
    assert went == (NAME,), why
    assert placed[0].aged == (timedelta(0), ONE_DAY), "a buy on the last close gave no age"

    #: a live price whose age was lost is never bought on as fresh
    read = rounds._live
    monkeypatch.setattr(rounds, "_live", lambda *a: (read(*a)[0], {}))
    went, why, _ = _lived(tmp_path / "lost", "rsi2_pullback", VUAG, 10)
    assert went == () and why and "not given how old its price is" in why[0], why

    #: and at the day's one send: a ticket's buy less any one input is refused naming it
    for left, said in {"": "", **NAMED, "aged": "how old its price is"}.items():
        root = tmp_path / f"without-{left or 'none'}"
        root.mkdir()
        broker = Pretend({VUSA: _bars(False)}, {})
        broker.open(TODAY)
        forty, age = Decimal(40), None if left == "aged" else AGE
        buy = Order(NAME, VUSA, 1, forty, Decimal(1), Decimal(35), session=TODAY, aged=age)
        told = GIVEN | (dict.fromkeys((left,)) if left in GIVEN else {})
        sent = day_send._send(root, broker, buy, incubation.SMALL, None, **told)
        if not left:
            assert sent.filled == 1, sent
            continue
        assert broker.submitted() == () and sent.blocker is Blocker.GATE, (left, sent)
        assert f"{NAME}: not sent, the gate was not given {said}" in (sent.reason or ""), sent
