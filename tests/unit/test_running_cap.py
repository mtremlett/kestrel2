"""The desk step's one order cap (R-RUNNER-576): a step's day round and its intraday round share
one round list, so together they ask the broker at most paper.MAX_ORDERS times; and those orders'
waits, with every other wait of a step whose broker is silent, end inside the step's time."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

import pytest
import test_placing as tp
from test_bar_rounds import _Flip
from test_reports import END
from test_running import MON, _desk, _step
from test_running_parts import FRI, _Account

from desk import (
    bar_rounds,
    book,
    day_send,
    goflat,
    keeper_live,
    kill,
    paper,
    placing,
    restop,
    rounds,
    running,
    watch,
)
from desk.book_parts import keep
from desk.broker import Fill
from desk.halt import Blocker
from desk.lines import YARDSTICK, Line
from desk.orders import Order, Settings


def test_a_step_with_a_day_and_an_intraday_round_sends_at_most_the_cap(
    monkeypatch: pytest.MonkeyPatch, tmp_path: object
) -> None:
    desk = replace(_desk(tmp_path)[0], rules={"flip": _Flip})  # type: ignore[arg-type]
    now, seen = datetime(2026, 12, 1, 9, 5, tzinfo=UTC), []
    monkeypatch.setattr(watch, "look", lambda *_, **__: watch.Look(now, (), {}))

    lists: list[list[book.Sent]] = []

    def day_round(*args: object, step: list[book.Sent] | None = None) -> None:
        lists.append(step if step is not None else args[5])  # type: ignore[arg-type]  # again: by place
        lists[-1].extend(book.Sent(f"d-{n}", 1, None, None) for n in range(paper.MAX_ORDERS))

    def intraday(*args: object) -> None:
        seen.append(len(args[4]))  # type: ignore[arg-type]  # the list the rounds before filled

    monkeypatch.setattr(rounds, "_again", lambda *_: {"LSE": {"x"}})
    monkeypatch.setattr(rounds, "_round", Mock(side_effect=day_round))
    monkeypatch.setattr(bar_rounds, "_intraday", Mock(side_effect=intraday))
    _step(monkeypatch, desk, now, [END], tp.EMPTY)
    assert len(lists) == 2 and lists[0] is lists[1], "the day's and the again round share a list"
    assert seen == [2 * paper.MAX_ORDERS], "the intraday round was handed the same spent list"


def test_a_step_of_six_silent_orders_a_recovery_and_every_stop_ends_inside_its_time(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Failure pattern 24, root-blocker row 158 c: the knock, four lines to recover, six orders and
    three stops, the broker silent on each: the waits it is really asked to sit through, added up,
    leave the step's margin whole, and everything left unasked is named for the next step."""
    waited = [paper.SECONDS]  #: the knock

    def silent(*_: object, **__: object) -> None:
        waited.append(paper.SECONDS)
        raise TimeoutError("timed out")

    def unfilled(_root: Path, _broker: object, order: Order, *_: object) -> book.Sent:
        waited.append(paper.FILL_SECONDS + paper.CLOSE_SECONDS)
        return book.Sent(order.order_id, 0, "withdrawn, not filled", Blocker.BROKER)

    account, names = _Account(monkeypatch, tmp_path, "gateway silent"), ("XXX", "YYY", "ZZZ", "WWW")
    for name in names[2:]:
        account.listings[name] = account._listing(Line(name, "LSE", "GBP", 1), "3")
        account.held.append(replace(account.held[0], symbol=name))
        book._record(tmp_path, [Fill(name, f"20261113-r-{name}", name, 3, Decimal(40), FRI)])
    levels = [(f"20261113-r-{name}-stop", Decimal(36)) for name in names]
    keep(tmp_path / book.STOPS, [book.LEVELS, *levels])
    monkeypatch.setattr(placing.Paper, "settle", silent)
    door = paper.Door(paper.DESK)
    broker = placing.Paper(account.listings, tmp_path, lambda: MON, door)
    did = running.recover(tmp_path, broker, account.listings, MON.date(), door, lambda: None)

    monkeypatch.setattr(book, "send", unfilled)
    round_: list[book.Sent] = []
    for n in range(6):
        order = Order(f"o-{n}", Line(f"L{n}", "LSE", "GBP", 1), 1, *map(Decimal, (5, 1, 4)))
        room, args = Settings(Decimal(10_000)), (None, None)
        round_.append(day_send._send(tmp_path, broker, order, room, *args, round_=round_))

    lost, stops = restop.Lost(), Mock(restop=silent)
    for name in names[:3]:
        assert not restop._moved(stops, name, f"{name}-stop", Decimal(1), lost)

    assert sum(waited) <= paper.STEP_SECONDS - paper.STEP_MARGIN, waited
    assert len(waited) == 1 + 2 + paper.MAX_ORDERS + 1, "a wait the cap does not count"
    assert (
        [d.split()[0] for d in did] == list(names)
        and "not asked" in did[2]
        and "not asked" in did[3]
    )
    carried = [s for s in round_ if s.blocker is Blocker.CARRIED]
    assert len(carried) == 6 - paper.MAX_ORDERS and all(
        "not sent today" in str(s.reason) for s in carried
    )
    assert len(lost.words) == 3 and lost.unasked == {"YYY-stop", "ZZZ-stop"}


def test_every_stop_of_both_markets_is_moved_before_a_round_waits_its_twenty_seconds_for_a_bar(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """RB-371: both markets open, a held line's stop still at 30 under a buy at 40, and a door that
    takes the whole of its 20 s at each market: the stop is moved, and both markets' passes made,
    while the clock still reads the step's own moment."""
    now = datetime(2026, 12, 1, 15, 5, tzinfo=UTC)
    clock, moved, passes, asked = [now], [], [], []

    def slow(owed: object) -> tuple[datetime, list[str]]:  # noqa: ARG001 - the door's form
        asked.append(clock[0])
        clock[0] += timedelta(seconds=keeper_live.ROUND_ASK_SECONDS)
        return clock[0], ["VUAG: unanswered"]

    desk = replace(_desk(tmp_path)[0], rules={"flip": _Flip}, fresh=slow)
    book._record(tmp_path, [Fill("1", "20261130-r-VUAG", "VUAG", 3, Decimal(40), now.date())])
    keep(tmp_path / book.STOPS, [book.LEVELS, ("20261130-r-VUAG-stop", Decimal(30))])
    resting = [{YARDSTICK.symbol: Decimal(30)}, {}]
    monkeypatch.setattr(placing.Paper, "sides", lambda _: resting)
    monkeypatch.setattr(
        placing.Paper, "restop", lambda _, name, level, *__: moved.append((name, level, clock[0]))
    )
    kill.drill(tmp_path, now)  # the day's own, which really goes flat: before the stand-in below
    monkeypatch.setattr(watch, "look", lambda *_, **__: watch.Look(now, (), {}))
    monkeypatch.setattr(running, "_collect", lambda *_: passes.append(("fills", clock[0])))
    monkeypatch.setattr(goflat, "step", lambda *_, **__: passes.append(("flat", clock[0])))
    monkeypatch.setattr(running, "_clean", lambda *_: True)
    monkeypatch.setattr(rounds, "_round", lambda *_, **__: passes.append(("day", clock[0])))
    monkeypatch.setattr(rounds, "_again", lambda *_: {})
    real = bar_rounds._restop

    def restop_(*args: object) -> list[book.Sent]:
        passes.append((str(args[2]), clock[0]))
        return real(*args)  # type: ignore[arg-type]

    monkeypatch.setattr(bar_rounds, "_restop", restop_)
    _step(monkeypatch, desk, now, [END], tp.EMPTY)
    assert moved == [("VUAG", Decimal(36), now)]
    assert passes == [(what, now) for what in ("fills", "flat", "day", "day", "LSE", "US")]
    assert asked == [now, now + timedelta(seconds=20)]
