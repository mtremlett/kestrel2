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

from desk import book, clearance, day, day_parts, listing, paper, reports, running_parts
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


def test_a_broker_silent_on_its_fills_is_said_and_the_step_goes_on(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / clearance.BESIDE).mkdir()
    one = (paper.Holding("DU1", "NVDA", "STK", "USD", Decimal(1)),)
    monkeypatch.setattr(paper, "whole", lambda *_, **__: paper.Account(one, ()))

    def silent(*_: object, **__: object) -> None:
        raise TimeoutError("30 s")

    monkeypatch.setattr(listing, "kept", silent)
    said = running_parts.order_test_leftovers(tmp_path / "desk", EVENING)
    assert said == ["the order tests' fills were not read: 30 s"]


def test_an_order_test_never_buys_more_than_one_share(monkeypatch: pytest.MonkeyPatch) -> None:
    run = _plan(monkeypatch)
    assert {o.quantity for o in (run.first, run.sale, run.zoo, run.zoo_sale, run.second)} == {1}
