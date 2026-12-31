"""A judged strategy's ticket sized on a live price more than two of its bars old is refused by
name, by the round itself (NORTH_STAR T8; root-blocker row 888), as the desk's own buy is."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from test_reports import IITU
from test_running import _desk

from desk import book, day, halt, rounds, tickets, venues
from desk.bars import Five, writing
from desk.broker import Pretend
from desk.command import PREFLIGHTS
from desk.halt import Blocker
from desk.store import Bar

EVE, TODAY = venues.sessions("LSE", date(2026, 11, 9), date(2026, 11, 17))[-2:]
FIVE = timedelta(minutes=5)
ANSWER = {"strategy": "dual-momentum", "verdict": "passed"}
NAME = f"{EVE:%Y%m%d}-inc_board dual momentum-IITU"


def _hand(root: Path) -> None:
    """The night's files: one judged strategy's ticket wants IITU, and this morning's check is
    READY."""
    board = root.parent / tickets.BOARD_KEPT
    board.parent.mkdir(exist_ok=True)
    board.write_text(json.dumps(ANSWER) + "\n", encoding="utf-8")
    row = {"strategy": "dual-momentum", "tier": "passed", "symbols": ["IITU"], "answer": ANSWER}
    words = json.dumps({"day": EVE.isoformat(), "tickets": [row | {"judged": tickets.DOLLARS}]})
    (root / tickets.TICKETS_ON).write_text(words, encoding="utf-8")
    ready = f"PREFLIGHT {TODAY:%a %d %b}: READY. words.\n"
    (root / PREFLIGHTS).write_text(ready, encoding="utf-8")


def _lived(home: Path, now: datetime, ended: datetime | None) -> tuple[Path, Pretend]:
    """London's round at now with the ticket handed; IITU's newest five-minute bar ended then, or
    None: the store holds no bar of it."""
    forty, root = Decimal(40), home / "desk"
    days = venues.sessions("LSE", date(2026, 9, 1), TODAY)
    bars = [Bar(on, forty, forty + 1, forty - 1, forty, 10**7) for on in days]
    broker = Pretend({IITU: bars}, {})
    broker.open(TODAY)
    desk = _desk(root, IITU=[b for b in bars if b.day < TODAY])[0]
    hot = home / "live.db"
    with writing(hot) as store:
        if ended:
            store.five(IITU, [Five(ended - FIVE, forty, forty, forty, forty, 1)])
    _hand(root)
    rounds._round(replace(desk, hot=hot), broker, "LSE", now)  # type: ignore[arg-type]
    return root, broker


def test_a_tickets_buy_on_a_live_price_over_two_bars_old_is_refused_by_name_and_a_fresh_one_goes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(day, "_decide", lambda *_: ())  #: the desk's own rules decide nothing here
    now = venues.hours("LSE", TODAY).open + timedelta(hours=1)

    for case, ended in (("fresh", now - 2 * FIVE), ("none", None)):
        root, broker = _lived(tmp_path / case, now, ended)
        assert broker.submitted() == (NAME,), (case, halt.morning(root, TODAY))
        assert book.positions(root) == {"IITU": 1}, case

    root, broker = _lived(tmp_path / "old", now, now - 5 * FIVE)
    assert broker.submitted() == (), "a ticket's buy went on a price 25 minutes old"
    why = [b.reason for b in halt.morning(root, TODAY)[Blocker.GATE] if b.order_id == NAME]
    assert why and "the price of IITU is 25 min old" in why[0], why
