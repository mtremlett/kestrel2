"""R-PAPER-11: a place whose word, fills and account do not agree halts buying, tells him once,
and the order that has gone is never sent again; a sale still goes."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from desk import book, halt
from desk.broker import Disconnected, Pretend, Report
from desk.halt import Stopped
from desk.lines import Line
from desk.orders import Order, Sale, Settings
from desk.placing import Unprotected
from desk.store import Bar

A, MON = Line("A", "LSE", "GBP", 1), date(2025, 11, 10)


BAR = Bar(MON, Decimal(50), Decimal(51), Decimal(49), Decimal(51), 1)
BUY, ROOM = Order("o-1", A, 10, *map(Decimal, (50, 1, 45))), Settings(Decimal(10_000))


def disagreeing(monkeypatch: pytest.MonkeyPatch) -> Pretend:
    """A broker whose place has gone, then finds the account does not agree."""
    broker = Pretend({A: (BAR,)}, {})
    broker.open(MON)
    place = broker.place

    def placed(order: Order | Sale) -> Report:
        place(order)
        raise Unprotected("o-1: these do not agree")

    monkeypatch.setattr(broker, "place", placed)
    return broker


def test_with_no_one_to_tell_a_line_found_under_its_stop_raises_and_the_switch_stays_off(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    agreed = disagreeing(monkeypatch)
    with pytest.raises(Unprotected):  #: book and broker agree: named for the caller
        book.send(tmp_path / "agree", agreed, BUY, ROOM)
    assert book.killed(tmp_path / "agree") is None and book.positions(tmp_path / "agree") == {
        "A": 10
    }
    assert book.send(tmp_path / "agree", agreed, BUY, ROOM).order_id == "o-1"  #: never sent twice
    assert agreed.submitted() == ("o-1",)
    odd = disagreeing(monkeypatch)
    monkeypatch.setattr(odd, "holdings", lambda: ())  #: the broker holds none: it disagrees
    with pytest.raises(book.Alarm):
        book.send(tmp_path / "odd", odd, BUY, ROOM)
    assert book.killed(tmp_path / "odd") is not None
    blip, held = disagreeing(monkeypatch), Pretend.holdings

    def lost() -> tuple[tuple[str, int], ...]:
        if blip.submitted():  #: the link drops once the order has gone
            raise Disconnected("blip")
        return held(blip)

    monkeypatch.setattr(blip, "holdings", lost)
    with pytest.raises(book.Alarm):  #: a re-read that cannot complete is no agreement
        book.send(tmp_path / "blip", blip, BUY, ROOM)
    assert book.killed(tmp_path / "blip") is not None


def test_a_place_that_disagrees_halts_buying_tells_him_once_and_a_sale_still_goes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    broker, told, buy, room = disagreeing(monkeypatch), [], BUY, ROOM
    sent = book.send(tmp_path, broker, buy, room, lambda name, words: told.append((name, words)))
    assert sent.filled == 10
    assert len(halt.in_force(tmp_path)) == 1 and book.killed(tmp_path) is None
    assert (
        [name for name, _ in told] == ["disagree o-1"]
        and "o-1" in told[0][1]
        and "do not agree" in told[0][1]
    )
    assert book.positions(tmp_path) == {"A": 10}, "fills unwritten"
    assert not (tmp_path / book.GOING).exists(), "the order is recorded as gone"
    monkeypatch.undo()
    assert book.send(tmp_path, broker, buy, room).order_id == "o-1"  #: asked, never sent again
    assert broker.submitted() == ("o-1",) and len(told) == 1
    with pytest.raises(Stopped, match="halt is in force"):
        book.send(tmp_path, broker, Order("o-2", A, 1, *map(Decimal, (50, 1, 45))), room)
    book.send(tmp_path, broker, Sale("s-1", A, sent.filled), room)
    assert broker.submitted() == ("o-1", "s-1")
