"""kill: one command stops every new order and cancels the working ones, the stops stay, the
desk says so, and only a drill that kept every promise is on the record."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import book, kill
from desk.broker import Crash, Fault, Pretend, Report
from desk.lines import Line
from desk.orders import Order, Refused, Sale, Settings
from desk.store import Bar

A, B, C = (Line(symbol, "LSE", "GBP", 1) for symbol in "ABC")
MON, TUE, ROOM = date(2025, 11, 10), date(2025, 11, 11), Settings(Decimal(10_000))
NOW, LATER = (datetime(2025, 11, 10, hour, 30, tzinfo=UTC) for hour in (9, 15))
WEEK = {
    line: tuple(Bar(on, Decimal(50), Decimal(51), Decimal(49), Decimal(51), 1) for on in (MON, TUE))
    for line in (A, B, C)
}


def _buy(root: Path, broker: Pretend, order_id: str, line: Line) -> book.Sent:
    return book.send(root, broker, Order(order_id, line, 10, *map(Decimal, (50, 1, 45))), ROOM)


def _desk(root: Path) -> Pretend:
    """A is held under its stop; B's order is left working by a desk that died."""
    broker = Pretend(WEEK, {"B": Fault.STRAND})
    broker.open(MON)
    _buy(root, broker, "o-1", A)
    with pytest.raises(Crash):
        _buy(root, broker, "o-2", B)
    return broker


def test_one_command_stops_new_orders_cancels_the_working_ones_and_says_so(tmp_path: Path) -> None:
    broker = _desk(tmp_path)
    said = kill.pull(tmp_path, broker, NOW, "the market is falling")
    assert said == kill.Killed(NOW, "the market is falling", ("o-2",), (("A", 10),), ())
    for part in ("ON", "2025-11-10 09:30 UTC", "the market is falling", "o-2", "A 10", "its stop"):
        assert part in said.words(), f"the desk did not say {part!r}: {said.words()}"
    with pytest.raises(Refused, match="o-3: .*kill switch"):
        _buy(tmp_path, broker, "o-3", C)
    with pytest.raises(Refused, match="s-1: .*kill switch"):
        book.send(tmp_path, broker, Sale("s-1", A, 10), ROOM)
    broker.open(TUE)
    assert broker.holdings() == (("A", 10),) == broker.stops(), "B filled, or A's stop was taken"
    twice = kill.pull(tmp_path, broker, LATER, " ")  #: no reason is no reason not to stop
    assert twice.cancelled == () and "(no reason given)" in twice.words(), "nothing was left"
    kill.release(tmp_path, LATER, "his word")
    assert _buy(tmp_path, broker, "o-3", C).filled == 10, "released, the desk still sent nothing"
    with pytest.raises(ValueError, match="not on"):
        kill.release(tmp_path, LATER, "released twice")
    broker.cancel_stop("A")  #: a holding with no stop is named, never passed over
    bare = kill.pull(tmp_path, broker, LATER, "again")
    assert bare.differ == ("A",) and "NOT the broker's on A" in bare.words()
    assert not kill.drilled(tmp_path, MON), "a pull or a release counted as a drill"


def test_the_switch_is_on_before_the_broker_is_asked_so_a_dead_line_still_stops_the_desk(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    broker = _desk(tmp_path)

    def dead() -> tuple[str, ...]:
        raise ConnectionError("the broker does not answer")

    monkeypatch.setattr(broker, "cancel", dead)
    monkeypatch.setattr(broker, "holdings", dead)  #: the refusal below asks the broker nothing
    with pytest.raises(ConnectionError):  #: stated, never a quiet "nothing was working"
        kill.pull(tmp_path, broker, NOW, "the line is down")
    with pytest.raises(Refused, match="the line is down"):
        _buy(tmp_path, broker, "o-3", C)
    assert broker.submitted() == ("o-1", "o-2")


def test_a_place_that_fails_unknown_pulls_the_switch_and_keeps_the_note(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    broker = _desk(tmp_path)

    def strange(order: Order | Sale) -> Report:
        broker._working[order.order_id] = order  # noqa: SLF001 - left working, as a strange failure may
        raise RuntimeError("the gateway sent gibberish")

    monkeypatch.setattr(broker, "place", strange)
    with pytest.raises(book.Alarm, match=r"o-3: .*gibberish.*kill switch is on"):
        _buy(tmp_path, broker, "o-3", C)
    assert "o-3" in str(book.killed(tmp_path)) and (tmp_path / book.GOING).exists()
    assert broker.working() == (), "the order the failed place left working was not cancelled"
    assert broker.stops() == (("A", 10),), "a stop resting to sell what is held was taken"
    with pytest.raises(Refused, match="o-4: .*kill switch"):
        _buy(tmp_path, broker, "o-4", C)


CANCEL = Pretend.cancel


@pytest.mark.parametrize(
    ("cancel", "broken"),
    [  #: a broker that cancels nothing; one that names the order and leaves it working;
        (lambda _: (), ("was cancelled", "never filled", "said so")),  #: and one that takes stops
        (lambda broker: tuple(broker._working), ("never filled", "stop still rests")),
        (lambda broker: broker._stops.clear() or CANCEL(broker), ("stop still rests",)),
    ],
)
def test_a_drill_at_a_broker_that_breaks_a_promise_names_it_and_is_not_on_the_record(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cancel: object, broken: tuple[str, ...]
) -> None:
    monkeypatch.setattr(Pretend, "cancel", cancel)
    with pytest.raises(kill.Failed) as failed:
        kill.drill(tmp_path, NOW)
    words = str(failed.value)
    assert all(promise in words for promise in broken) and "refused" not in words, words
    assert not kill.drilled(tmp_path, MON) and not list(tmp_path.iterdir()), "recorded as a drill"


def test_a_drill_that_keeps_every_promise_is_on_the_record_for_a_month(tmp_path: Path) -> None:
    assert not kill.drilled(tmp_path, MON)
    kept = kill.drill(tmp_path, NOW)
    assert len(kept) == 11 and all("DRILL" not in promise for promise in kept)
    assert book.killed(tmp_path) is None, "the drill stopped the real desk"
    assert [p.name for p in tmp_path.iterdir()] == [book.SWITCH], "it wrote in the desk's books"
    assert [day for day in range(-1, 33) if kill.drilled(tmp_path, MON + timedelta(day))] == list(
        range(32)
    ), "a drill counts from its own day for 31 more"


def test_his_typed_release_turns_the_switch_off_in_his_words_and_refuses_when_off(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    book.turn(tmp_path, book.Switch.ON, NOW, "the link fell mid-send")
    typed = [str(tmp_path), "release"]
    assert kill.main([*typed, "  "], lambda: LATER) == 1 and book.killed(tmp_path)
    assert "no reason" in capsys.readouterr().out
    assert kill.main([*typed, "book checked"], lambda: LATER) == 0
    said = capsys.readouterr().out
    assert book.killed(tmp_path) is None
    assert book.switch(tmp_path)[-1] == (LATER, book.Switch.OFF, "book checked")
    assert all(word in said for word in ("the link fell mid-send", "book checked", "no drill"))
    assert kill.main([*typed, "again"], lambda: LATER) == 1
    assert "not on" in capsys.readouterr().out and book.switch(tmp_path)[-1][2] == "book checked"


def test_the_drill_also_goes_flat_and_a_go_flat_that_sells_nothing_is_no_drill(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """EMG-02: one action sells everything, and the drill proves it, whatever the hour."""
    for hour in (5, 9):
        root = tmp_path / str(hour)
        root.mkdir()
        kept = kill.drill(root, datetime(2025, 11, 10, hour, 30, tzinfo=UTC))
        assert sum("go flat" in promise for promise in kept) == 3, f"not drilled: {kept}"
    broken = tmp_path / "broken"
    broken.mkdir()
    monkeypatch.setattr("desk.goflat._held", lambda *_args: [])  # go flat itself, broken inside
    with pytest.raises(kill.Failed, match="go flat"):
        kill.drill(broken, datetime(2025, 11, 10, 9, 30, tzinfo=UTC))
    assert not list(broken.iterdir()), "a broken drill went on the record"
