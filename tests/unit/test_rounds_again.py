"""The round owed once more (R-RUNNER-395): only orders the desk itself cancelled go again."""

from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest
from test_day_standing import BARS, ROOM, TUE, A, _In
from test_running import MON

from desk import book, command, day, halt, paper, restop, rounds, running_notes, strategy, venues
from desk.broker import Pretend
from desk.halt import Blocker
from desk.lines import LINES
from desk.running_notes import Desk

LSE = [line.symbol for line in LINES if line.venue == "LSE"][:3]
TODAY = MON.date()
BAR = f"{TODAY - timedelta(days=3):%Y%m%d}"  #: an order is dated its bar's session, the Friday


def _plant(root: Path, cancelled: list[str], noted: tuple[str, ...] = ("orders LSE",)) -> None:
    book._write(root / book.CANCELS, [[f"{BAR}-s-{s}", TODAY.isoformat()] for s in cancelled])
    for what in noted:
        running_notes._note(root, MON, what, "x")


def test_only_the_desks_own_cancels_go_again_once_and_not_after_the_close(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    look, open_ = SimpleNamespace(), venues.hours("LSE", TODAY).open
    assert rounds._again(tmp_path, open_, look) == {}  # type: ignore[arg-type]  # no cancels
    _plant(tmp_path, LSE[:2])  # a third order was refused or cancelled by the broker: not listed
    now = open_ + timedelta(minutes=30)
    assert rounds._again(tmp_path, now, look) == {"LSE": set(LSE[:2])}  # type: ignore[arg-type]
    assert rounds._again(tmp_path, now, None) == {}  # the look failed
    fill = SimpleNamespace(order_id=f"{BAR}-s-{LSE[0]}-r1", day=TODAY)
    monkeypatch.setattr(book, "fills", lambda _root: [fill])  # one went again and filled
    assert rounds._again(tmp_path, now, look) == {"LSE": {LSE[1]}}  # type: ignore[arg-type]
    after = venues.hours("LSE", TODAY).close + timedelta(minutes=1)
    assert rounds._again(tmp_path, after, look) == {}  # type: ignore[arg-type]
    running_notes._note(tmp_path, now, "orders LSE again", "x")
    assert rounds._again(tmp_path, now, look) == {}  # type: ignore[arg-type]  # never a third


def test_a_round_handed_a_full_step_list_sends_nothing_and_carries_its_orders(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """THE STEP'S ONE CAP (R-RUNNER-576): a round handed the step's list holding MAX_ORDERS sends
    nothing and carries its orders; unhanded, it keeps its own list and sends."""
    monkeypatch.setattr(strategy, "STRATEGIES", {"desk_in": _In})
    rates, broker = {"GBP": Decimal(1)}, Pretend(BARS, {})
    broker.open(TUE)
    spent = [book.Sent(f"s-{n}", 1, None, None) for n in range(paper.MAX_ORDERS)]
    args = (tmp_path, {A: BARS[A][:1]}, broker, ROOM, TUE, rates)
    (answer,) = day.trade(*args, step=spent)
    assert (answer.filled, answer.blocker) == (0, Blocker.CARRIED) and not broker.submitted()
    assert len(spent) == paper.MAX_ORDERS + 1, "the step's list grew by the round's answer"
    (sent,) = day.trade(tmp_path / "own", *args[1:])
    assert sent.filled > 0 and len(broker.submitted()) == 1


def _a_desk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Desk, Pretend, datetime]:
    """A desk whose rounds trade A alone, always in, its stops left alone, half an hour in."""
    from test_running import _desk

    monkeypatch.setattr(strategy, "STRATEGIES", {"desk_in": _In})
    monkeypatch.setattr(restop, "move", lambda *_: {})
    monkeypatch.setattr(rounds, "_fit", lambda *_: ({A: BARS[A][:1]}, [], TUE))
    monkeypatch.setattr(rounds, "TRADED", (A,))
    broker = Pretend(BARS, {})
    broker.open(TUE)
    return _desk(tmp_path)[0], broker, venues.hours("LSE", TUE).open + timedelta(minutes=30)


def test_an_again_round_the_step_list_carried_is_owed_next_step(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A round records itself made only for what it sent: a spent step list leaves it owed."""
    desk, broker, now = _a_desk(tmp_path, monkeypatch)
    _plant(tmp_path, [])
    spent = [book.Sent(f"s-{n}", 1, None, None) for n in range(paper.MAX_ORDERS)]
    rounds._round(desk, broker, "LSE", now, {A.symbol}, spent)  # type: ignore[arg-type]
    assert not broker.submitted()
    assert running_notes.notes(tmp_path)[-1].what == "orders LSE again, carried"
    rounds._round(desk, broker, "LSE", now, {A.symbol}, [])  # type: ignore[arg-type]
    assert len(broker.submitted()) == 1
    assert running_notes.notes(tmp_path)[-1].what == "orders LSE again"


def test_carried_orders_are_resent_once_at_the_next_step(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """THE ROUND CAP (money-round-cap; R-RUNNER-473, 576; pattern 24): a round handed the step's
    spent list sends nothing and puts its order, dated its bar's session, on today's morning list
    as CARRIED; the next step sends it once, under its own id (the broker never held it), and
    never a third time."""
    desk, broker, now = _a_desk(tmp_path, monkeypatch)
    look, spent = (
        SimpleNamespace(),
        [book.Sent(f"s-{n}", 1, None, None) for n in range(paper.MAX_ORDERS)],
    )
    rounds._round(desk, broker, "LSE", now, step=spent)  # type: ignore[arg-type]
    (carried,) = halt.morning(tmp_path, TUE)[Blocker.CARRIED]
    assert not broker.submitted() and running_notes.notes(tmp_path)[-1].what == "orders LSE"
    assert rounds._again(tmp_path, now, look) == {"LSE": {A.symbol}}  # type: ignore[arg-type]
    rounds._round(desk, broker, "LSE", now, {A.symbol}, [])  # type: ignore[arg-type]
    assert broker.submitted() == (carried.order_id,)
    assert rounds._again(tmp_path, now, look) == {}  # type: ignore[arg-type]  # never a third


def test_a_round_whose_link_was_lost_at_its_start_is_owed_once_more_and_then_sends(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A 2110 reading the fills at the round's start sends nothing and lists the signal under
    BROKER; the next step sends it, the fills read first."""
    from desk.broker import Disconnected

    desk, broker, now = _a_desk(tmp_path, monkeypatch)
    real, calls = broker.fills, []

    def blip() -> tuple[object, ...]:
        calls.append(1)
        if len(calls) == 1:
            raise Disconnected("the gateway says 2110")
        return tuple(real())

    monkeypatch.setattr(broker, "fills", blip)
    rounds._round(desk, broker, "LSE", now)  # type: ignore[arg-type]
    (listed,) = halt.morning(tmp_path, TUE)[Blocker.BROKER]
    assert not broker.submitted() and "2110" in listed.reason
    assert rounds._again(tmp_path, now, SimpleNamespace()) == {"LSE": {A.symbol}}  # type: ignore[arg-type]
    rounds._round(desk, broker, "LSE", now, {A.symbol}, [])  # type: ignore[arg-type]
    assert len(broker.submitted()) == 1


def test_buys_the_pre_flights_halt_refused_are_judged_again_once_it_lifts_and_a_hand_halts_are_not(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A buy refused under the pre-flight's halt is owed once more when that halt lifts the same
    day, judged afresh and sent once; one refused under his halt, or the day's loss, is not."""
    look = SimpleNamespace()
    for caller, owed in ((command.PREFLIGHT, True), (halt.OPERATOR, False), ("send path", False)):
        root = tmp_path / caller.replace(" ", "")
        desk, broker, now = _a_desk(root, monkeypatch)
        called = halt.call(
            root, now - timedelta(minutes=5), "a halt", caller, caller == halt.OPERATOR
        )
        rounds._round(desk, broker, "LSE", now)  # type: ignore[arg-type]
        assert not broker.submitted() and halt.morning(root, TUE)[Blocker.HALT]
        assert rounds._again(root, now, look) == {}  # type: ignore[arg-type]  # still in force
        halt.lift(root, called, now, "lifted", caller)
        assert rounds._again(root, now, look) == ({"LSE": {A.symbol}} if owed else {})  # type: ignore[arg-type]
        if owed:
            rounds._round(desk, broker, "LSE", now, {A.symbol}, [])  # type: ignore[arg-type]
            assert len(broker.submitted()) == 1
            assert rounds._again(root, now, look) == {}  # type: ignore[arg-type]  # never twice
