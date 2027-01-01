"""R-PAPER-11: a place whose word, fills and account do not agree halts buying, tells him once,
and the order that has gone is never sent again; a sale still goes."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from test_day_send_untold import AGE, GIVEN

from desk import book, day_send, halt
from desk.book_parts import keep
from desk.broker import Disconnected, Pretend, Report
from desk.halt import Blocker, Stopped
from desk.lines import Line
from desk.orders import Order, Sale, Settings
from desk.placing import Unprotected
from desk.store import Bar

A, MON = Line("A", "LSE", "GBP", 1), date(2025, 11, 10)
SET = Settings(Decimal(10_000))


def test_a_place_that_disagrees_halts_buying_tells_him_once_and_a_sale_still_goes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bar = Bar(MON, Decimal(50), Decimal(51), Decimal(49), Decimal(51), 1)
    broker, quiet, told = Pretend({A: (bar,)}, {}), Pretend({A: (bar,)}, {}), []
    broker.open(MON)
    quiet.open(MON)

    def disagree(broker: Pretend) -> Callable[[Order | Sale], Report]:
        place = broker.place

        def placed(order: Order | Sale) -> Report:
            place(order)  #: the order has gone, then the door finds the account does not agree
            raise Unprotected("o-1: these do not agree")

        return placed

    monkeypatch.setattr(broker, "place", disagree(broker))
    monkeypatch.setattr(quiet, "place", disagree(quiet))
    buy, room = Order("o-1", A, 10, *map(Decimal, (50, 1, 45))), Settings(Decimal(10_000))
    with pytest.raises(Unprotected):  #: no one to tell: the line under its stop, the caller's
        book.send(tmp_path / "quiet", quiet, buy, room)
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


def _gone_then(broker: Pretend, after: Callable[[], None]) -> None:
    """The order goes to the broker; then after; then the door finds the account disagrees."""
    place = broker.place

    def placed(order: Order | Sale) -> Report:
        place(order)
        after()
        raise Unprotected(f"{order.order_id}: the account's A went from 0 to 0: these do not agree")

    broker.place = placed  # type: ignore[method-assign]


def test_with_no_one_to_tell_a_line_found_under_its_stop_raises_and_the_switch_stays_off(
    tmp_path: Path,
) -> None:
    """15:25 Thu 3 Dec, conformance's MSTR: the buy filled and its stop sold at once, the account
    read 0 -> 0. Book and broker agree on the line, so it is the caller's finding, never the
    switch; a line left held without its stop, or a place failed unknown, still pulls it."""
    bar = Bar(MON, Decimal(50), Decimal(51), Decimal(49), Decimal(51), 1)
    fell = Bar(MON + timedelta(days=1), Decimal(44), Decimal(44), Decimal(40), Decimal(41), 1)
    room, worlds = Settings(Decimal(10_000)), [Pretend({A: (bar, fell)}, {}) for _ in range(4)]
    for broker in worlds:
        broker.open(MON)
    buy = Order("o-1", A, 10, *map(Decimal, (50, 1, 45)))
    flat, bare, unknown, protected = (tmp_path / name for name in ("f", "b", "u", "p"))
    for root in (flat, protected):  #: kept before any round: a stop's sale is judged a gap at it
        book.record_rates(root, MON, {"GBP": Decimal(1)})

    _gone_then(worlds[0], lambda: worlds[0].open(fell.day))  #: its stop sold it: flat, as found
    _gone_then(worlds[1], lambda: worlds[1].cancel_stop("A"))  #: 10 held, no stop: bare
    _gone_then(worlds[3], lambda: None)  #: 10 held under the buy's stop
    with pytest.raises(Unprotected, match="do not agree"):
        book.send(flat, worlds[0], buy, room)
    assert book.killed(flat) is None and not (flat / book.GOING).exists()
    with pytest.raises(Unprotected):
        book.send(protected, worlds[3], buy, room)
    assert book.killed(protected) is None and book.positions(protected) == {"A": 10}
    with pytest.raises(book.Alarm):
        book.send(bare, worlds[1], buy, room)
    assert "kill switch is on" in (book.killed(bare) or "")

    def lost(order: Order | Sale) -> Report:  #: an order the broker may hold: pattern 23
        raise RuntimeError(f"{order.order_id}: the gateway said 326")

    worlds[2].place = lost  # type: ignore[method-assign]
    with pytest.raises(book.Alarm):
        book.send(unknown, worlds[2], buy, room)
    assert book.killed(unknown) is not None


@pytest.mark.parametrize(("fell", "halted"), [(44, False), (25, True)])
def test_a_stop_sold_at_a_gap_as_its_buy_disagreed_halts_buying_and_the_id_sent_is_the_one_said(
    tmp_path: Path, fell: int, halted: bool
) -> None:
    """STP-10 through the same door: the line read again takes the stop's sale by the send's own
    collect, so a gap past the limit halts as any other. The order the desk cancelled that morning
    went again as -r1: its shares are said under that id, never none under the first."""
    today = datetime.now(UTC).date()
    bar = Bar(MON, Decimal(50), Decimal(51), Decimal(49), Decimal(51), 1)
    gap = Bar(MON + timedelta(days=1), *(Decimal(fell),) * 4, 1)
    broker = Pretend({A: (bar, gap)}, {})
    broker.open(MON)
    book.record_rates(tmp_path, MON, {"GBP": Decimal(1)})
    keep(tmp_path / book.CANCELS, [("o-1", today.isoformat())])
    report = broker.report
    ended = Report("o-1", (), "o-1: Cancelled")
    broker.report = lambda order_id: ended if order_id == "o-1" else report(order_id)  # type: ignore[method-assign]
    _gone_then(broker, lambda: broker.open(gap.day))
    buy = Order("o-1", A, 39, *map(Decimal, (50, 1, 45)), aged=AGE)
    room = Settings(Decimal(10_000))
    sent = day_send._send(tmp_path, broker, buy, room, None, **GIVEN)
    assert (sent.order_id, sent.filled, sent.asked) == ("o-1-r1", 39, 39)
    assert sent.blocker is Blocker.BROKER and "do not agree" in str(sent.reason)
    assert bool(halt.in_force(tmp_path)) is halted and book.killed(tmp_path) is None


@pytest.mark.parametrize(
    "lost",
    [Disconnected("2110: the gateway lost its link"), ConnectionError("refused"), TimeoutError()],
)
def test_with_no_one_to_tell_a_line_that_cannot_be_read_again_pulls_the_switch(
    tmp_path: Path, lost: Exception
) -> None:
    """Fail safe (B1, pattern 23): only a read that COMPLETES and finds the line as the book has
    it leaves the switch off; one that cannot finish pulls it, the Alarm raised, never a Sent."""
    bar = Bar(MON, Decimal(50), Decimal(51), Decimal(49), Decimal(51), 1)
    broker = Pretend({A: (bar,)}, {})
    broker.open(MON)

    def unread() -> tuple[tuple[str, int], ...]:
        raise lost

    def bare_and_unread() -> None:  #: 10 held bare, and the account read fails from now
        broker.cancel_stop("A")
        broker.holdings = unread  # type: ignore[method-assign]

    _gone_then(broker, bare_and_unread)
    with pytest.raises(book.Alarm, match="kill switch is on"):
        book.send(tmp_path, broker, Order("o-1", A, 10, *map(Decimal, (50, 1, 45))), SET)
    assert "kill switch is on" in (book.killed(tmp_path) or "")
