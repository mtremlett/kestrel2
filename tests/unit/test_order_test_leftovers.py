"""RB-571: what an order test leaves on the paper account is booked to the tests' own book, from
the broker's word of their own order numbers, before the day's record is made, so it never fails the
desk's BOOK; a difference in the desk's own shares still does."""

from __future__ import annotations

import csv
from datetime import UTC, datetime, time
from decimal import Decimal
from pathlib import Path

import pytest
from test_conformance import _plan
from test_day import DAYS, MARKET, ROOM
from test_reports import CENT

from desk import (
    book,
    clearance,
    conformance_parts,
    day,
    day_parts,
    listing,
    paper,
    reports,
    running_parts,
)
from desk.broker import Fill, Pretend
from desk.lines import LINES, YARDSTICK
from desk.listing import Listing
from desk.orders import Order
from desk.store import Bar

NVDA = next(x for x in LINES if x.symbol == "NVDA")
ON = DAYS[21]
EVENING = datetime.combine(ON, time(21, 50), UTC)
BUY = "20250203-conf3us2005-NVDA"
DESKS = "20250203-rsi2_pullback-NVDA"
AT = Decimal(50)
BARS = (Bar(ON, AT, AT + 1, AT - 1, AT, 10**7),)
Told = tuple[tuple[str, str, int], ...]  #: each fill the broker tells: client, order, shares


def _told(rows: Told) -> tuple[reports.Execution, ...]:
    made = datetime.combine(ON, time(15, 6))  # noqa: DTZ001 - the exchange's own clock, beside it
    return tuple(
        reports.Execution(
            f"e{n}.01", client, ref, "DU1", "9", "NVDA", Decimal(shares), AT, made, "US/Eastern"
        )
        for n, (client, ref, shares) in enumerate(rows)
    )


def _evening(
    patch: pytest.MonkeyPatch, home: Path, owned: int, booked: int, held: int, told: Told
) -> day.Record:
    """The desk's evening step: owned NVDA in the desk's book, booked in the order tests', held at
    the broker, which tells the fills told; the clear-up, then the day's record."""
    desk, tests = home / "desk", home / clearance.BESIDE
    tests.mkdir(exist_ok=True)
    broker = Pretend({NVDA: BARS, YARDSTICK: MARKET[YARDSTICK]}, {})
    broker.open(ON)
    book.record_rates(desk, ON, {"USD": Decimal(1), "GBP": Decimal(1)})
    if owned:
        book.send(desk, broker, Order(DESKS, NVDA, owned, AT, Decimal(1), Decimal(45)), ROOM)
    if booked:
        book._record(tests, [Fill("old", BUY, "NVDA", booked, AT, ON)])
    if held != owned:
        broker.inject("NVDA", held - owned)
    names = (paper.Holding("DU1", "NVDA", "STK", "USD", Decimal(held)),) if held else ()
    patch.setattr(paper, "whole", lambda *_, **__: paper.Account(names, ()))
    patch.setattr(reports, "read", lambda *_, **__: _told(told))
    listed = {"NVDA": Listing(NVDA, "9", "NASDAQ", 1, CENT)}
    patch.setattr(listing, "kept", lambda *_, **__: listed)
    running_parts.order_test_leftovers(desk, EVENING)
    return day.publish(desk, {NVDA: BARS, YARDSTICK: MARKET[YARDSTICK]}, broker, ROOM, ON)


def _trail(home: Path, *rows: tuple[str, str, str]) -> None:
    """The order tests' own kept trail of what they sent: order, event, shares."""
    (home / clearance.BESIDE).mkdir(exist_ok=True)
    with (home / clearance.BESIDE / "order_times.csv").open("w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow(("order_id", "event", "at", "shares"))
        csv.writer(f).writerows((o, e, f"{ON}T20:06:02+00:00", n) for o, e, n in rows)


@pytest.mark.parametrize(
    ("owned", "booked", "held", "told", "left"),
    [
        #: 15 Dec: the buy timed out, filled in parts, and no stop rests
        (0, 0, 486, (("232", BUY, 100), ("232", BUY, 100), ("232", BUY, 286)), 486),
        #: the same on a line the desk holds too
        (5, 0, 6, (("222", DESKS, 5), ("232", BUY, 1)), 1),
        #: 9 Dec: the test's stop sold its booked share after the run had ended
        (0, 1, 0, (("232", f"{BUY}-stop", -1),), 0),
        (5, 1, 5, (("232", f"{BUY}-stop", -1),), 0),
        #: one test's share booked, another's not
        (0, 1, 2, (("223", BUY.replace("us", "lse"), 1),), 2),
    ],
)
def test_a_dead_order_tests_shares_are_its_own_sides_and_the_desks_book_holds(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    owned: int,
    booked: int,
    held: int,
    told: Told,
    left: int,
) -> None:
    _trail(tmp_path, (BUY, "sent", ""), (BUY, "accepted", ""))
    record = _evening(monkeypatch, tmp_path, owned, booked, held, told)
    assert (record.mismatches, day_parts.Clause.BOOK in record.clauses) == ((), True)
    assert book.positions(tmp_path / clearance.BESIDE) == ({"NVDA": left} if left else {})
    assert book.positions(tmp_path / "desk") == ({"NVDA": owned} if owned else {})


@pytest.mark.parametrize(
    ("owned", "booked", "held", "told"),
    [
        (5, 0, 7, (("222", DESKS, 5), ("232", BUY, 1))),  # one the tests' own, one nobody's
        (5, 0, 4, (("222", DESKS, 5),)),  # the desk's own share gone
        (0, 0, 1, (("222", DESKS, 1),)),  # the desk's own buy, not in its book
        (0, 0, 1, (("31", BUY, 1),)),  # another program's, under a name like a test's
        (5, 1, 4, (("232", f"{BUY}-stop", -1),)),  # the test's sale told, a desk share gone too
    ],
)
def test_a_real_difference_in_the_desks_own_shares_still_fails_its_book(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    owned: int,
    booked: int,
    held: int,
    told: Told,
) -> None:
    record = _evening(monkeypatch, tmp_path, owned, booked, held, told)
    assert (record.mismatches, record.counts, record.profit) == (("NVDA",), False, None)
    kept = {"NVDA": booked} if booked else {}
    assert book.positions(tmp_path / clearance.BESIDE) == kept, "laid at the tests' door by a guess"


def test_a_clean_runs_booked_buy_never_explains_a_stray_share(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The trail never holds a stop's sale, so a clean run's last buy reads as still held; now
    each buy is one share, a stray share of the desk's would pass for it. The tests' own book
    has that buy and its sale: it explains nothing."""
    _trail(tmp_path, (BUY, "sent", ""), (BUY, "accepted", ""), (BUY, "fill", "1"))
    done = [Fill("a", BUY, "NVDA", 1, AT, ON), Fill("b", f"{BUY}-stop", "NVDA", -1, AT, ON)]
    book._record(tmp_path / clearance.BESIDE, done)
    record = _evening(monkeypatch, tmp_path, 0, 0, 1, ())
    assert record.mismatches == ("NVDA",)


def _stopped(client: str) -> paper.Account:
    """One NVDA held under the stop of the order test's buy."""
    one = paper.Holding("DU1", "NVDA", "STK", "USD", Decimal(1))
    stop = paper.Resting(
        "9", "7", client, "DU1", "NVDA", "SELL", Decimal(1), "STP", "5", f"{BUY}-stop",
        "PreSubmitted", Decimal(1), Decimal(45),
    )  # fmt: skip
    return paper.Account((one,), (stop,))


@pytest.mark.parametrize("filled", [False, True])
def test_a_share_stood_in_for_and_since_sold_never_explains_a_later_stray_share(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, filled: bool
) -> None:
    """A dead run's share, booked from its resting stop, is that run's buy: once a later run has
    sold it, the buy's row in the trail (accepted, or filled) explains no share of the desk's."""
    tests, rows = tmp_path / clearance.BESIDE, [(BUY, "sent", ""), (BUY, "accepted", "")]
    rows += [(BUY, "fill", "1")] if filled else []
    _trail(tmp_path, *rows)
    door = paper.Door(232)
    assert conformance_parts.booked(tests, _stopped("232"), door, ON) != ()
    assert [f.order_id for f in book.fills(tests)] == [BUY]
    sale = "20250203-conf8us2101-NVDA"
    book._record(tests, [Fill("s", sale, "NVDA", -1, AT, ON)])
    record = _evening(monkeypatch, tmp_path, 0, 0, 1, ())
    assert record.mismatches == ("NVDA",)
    _trail(tmp_path, *rows, (sale, "sent", ""), (sale, "accepted", ""), (sale, "fill", "1"))
    assert (
        conformance_parts.booked(tests, paper.Account(_stopped("232").holdings, ()), door, ON) == ()
    )


def test_a_broker_silent_on_its_fills_is_said_and_nothing_is_guessed_until_it_answers(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A share guessed at while the broker was silent would be booked again once its real fill was
    told, and its stop's sale never: it waits, said, for the next step."""
    tests = tmp_path / clearance.BESIDE
    tests.mkdir()
    monkeypatch.setattr(paper, "whole", lambda *_, **__: _stopped("232"))

    def silent(*_: object, **__: object) -> None:
        raise TimeoutError("30 s")

    monkeypatch.setattr(listing, "kept", silent)
    said = running_parts.order_test_leftovers(tmp_path / "desk", EVENING)
    assert said == ["the order tests' fills were not read: 30 s"]
    assert book.fills(tests) == ()
    told: Told = (("232", BUY, 1), ("232", f"{BUY}-stop", -1))  # it answers after the stop sold
    assert _evening(monkeypatch, tmp_path, 0, 0, 0, told).mismatches == ()


def test_shares_that_moved_while_the_fills_were_read_are_judged_on_the_account_as_it_is_now(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / clearance.BESIDE).mkdir()
    reads = iter([_stopped("232"), paper.Account((), ())])
    monkeypatch.setattr(paper, "whole", lambda *_, **__: next(reads))
    monkeypatch.setattr(listing, "kept", lambda *_, **__: {})
    monkeypatch.setattr(reports, "read", lambda *_, **__: ())
    assert running_parts.order_test_leftovers(tmp_path / "desk", EVENING) == []
    assert book.fills(tmp_path / clearance.BESIDE) == ()


def test_a_stand_in_gives_way_to_its_real_fill_once_told_and_is_never_counted_beside_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A share stood in for, then its real buy told the same day: one share, at its real price; a
    stray share beside it is still named, and its stop's sale closes it."""
    tests = tmp_path / clearance.BESIDE
    conformance_parts.booked(tests, _stopped("232"), paper.Door(232), ON)
    buy: Told = (("232", BUY, 1),)
    record = _evening(monkeypatch, tmp_path, 0, 0, 2, buy)
    assert record.mismatches == ("NVDA",)
    assert [(f.execution_id, f.price) for f in book.fills(tests)] == [("e0.01", AT)]


def test_a_stop_left_resting_after_its_share_was_sold_covers_no_later_stray_share(
    tmp_path: Path,
) -> None:
    tests = tmp_path / clearance.BESIDE
    done = [Fill("a", BUY, "NVDA", 1, AT, ON), Fill("b", f"{BUY}x", "NVDA", -1, AT, ON)]
    book._record(tests, done)
    assert conformance_parts.booked(tests, _stopped("232"), paper.Door(232), ON) == ()
    assert book.positions(tests) == {}


def test_an_order_test_on_another_line_is_still_cancelled_while_the_fills_are_unread(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / clearance.BESIDE).mkdir()
    monkeypatch.setattr(paper, "whole", lambda *_, **__: _stopped("232"))

    def silent(*_: object, **__: object) -> None:
        raise TimeoutError("30 s")

    asked = list[set[str]]()

    def cancel(_door: object, _account: object, held: set[str]) -> list[str]:
        asked.append(set(held))
        return []

    monkeypatch.setattr(listing, "kept", silent)
    monkeypatch.setattr(conformance_parts, "cancel_leftovers", cancel)
    said = running_parts.order_test_leftovers(tmp_path / "desk", EVENING)
    assert said == ["the order tests' fills were not read: 30 s"]
    assert asked == [{"NVDA"}, {"NVDA"}], "an unbooked share's stop would be cancelled"


def test_an_order_test_never_buys_more_than_one_share(monkeypatch: pytest.MonkeyPatch) -> None:
    run = _plan(monkeypatch)
    assert {o.quantity for o in (run.first, run.sale, run.zoo, run.zoo_sale, run.second)} == {1}
