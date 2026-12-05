"""A round moves each held line's stop to 10% under its own fill, once (R-RUNNER-220)."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
import test_placing as tp
from test_reports import AAPL, IITU
from test_running import DAY, FLAT_, ID, MON, VOLUME, _desk

from desk import book, day, restop, rounds, running_notes, venues
from desk.bars import Five, writing
from desk.book_parts import keep
from desk.broker import Fill, Pretend, Report
from desk.lines import YARDSTICK
from desk.orders import Order, Refused, Sale, Settings
from desk.store import Bar


def test_a_round_moves_each_held_lines_stop_under_its_fill_once(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(day, "trade", lambda *_, **__: ())
    held = {"IB1T": ("4.8825", "4.6602"), "MSTR": ("104.92", "100.458")}
    fills = [Fill(f"x{s}", f"o-{s}", s, 1, Decimal(p), MON.date()) for s, (p, _) in held.items()]
    book._record(tmp_path, fills)
    sent: list[tuple[str, Decimal]] = []
    rests = {s: Decimal(old) for s, (_, old) in held.items()}

    class Broker:
        sides = staticmethod(lambda: (tuple((s, 1) for s in rests), ()))
        restop = staticmethod(lambda s, level: sent.append((s, level)))

    for venue in ("LSE", "US", "LSE"):  #: the last round finds the levels kept
        rounds._round(_desk(tmp_path)[0], Broker(), venue, MON)  # type: ignore[arg-type]
    assert sent == [("IB1T", Decimal("4.39425")), ("MSTR", Decimal("94.428"))]


def test_a_round_hands_the_day_each_lines_live_price_from_the_fast_store(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """R-MONEY-74: the latest ended five-minute bar today; none before one ends, never old."""
    seen: list[object] = []

    def trade(*_: object, live: object, **__: object) -> tuple[()]:
        seen.append(live)
        return ()

    monkeypatch.setattr(day, "trade", trade)
    monkeypatch.setattr(restop, "move", lambda *_: {})
    desk, _ = _desk(tmp_path)
    opened = venues.hours("LSE", MON.date()).open
    prior = venues.hours("LSE", venues.sessions("LSE", date(2026, 11, 1), MON.date())[-2]).open
    hot = tmp_path / "live.db"
    with writing(hot) as store:  #: yesterday's, the first, the last ended, and one still forming
        at = {
            prior: 9,
            opened: 2,
            opened + timedelta(minutes=25): 3,
            opened + timedelta(minutes=30): 4,
        }
        store.five(YARDSTICK, [Five(t, *(Decimal(p),) * 4, 1) for t, p in at.items()])
    for minutes in (3, 30, 32):  #: no bar of today ended yet; one ends exactly now; one forming
        rounds._round(replace(desk, hot=hot), None, "LSE", opened + timedelta(minutes=minutes))  # type: ignore[arg-type]
    assert seen == [{}, {"VUAG": Decimal(3)}, {"VUAG": Decimal(3)}]


def test_a_held_line_left_out_of_a_round_is_told_apart_with_its_stop(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(day, "trade", lambda *_, **__: ())
    monkeypatch.setattr(restop, "move", lambda *_: {})
    book._record(tmp_path, [Fill("x", "o-IITU", "IITU", 1, Decimal(36), MON.date())])
    keep(tmp_path / book.STOPS, [book.LEVELS, ("o-IITU-stop", "32.4")])
    desk = _desk(tmp_path, IITU=FLAT_)[0]
    rounds._round(desk, None, "LSE", MON + DAY)  # type: ignore[arg-type]
    words = running_notes.notes(tmp_path)[-1].words
    assert "IITU held, not judged today: no bar of Mon 16 Nov; its stop rests at 32.4." in words
    assert (
        words.endswith("32.4.") and "Left out, parked or with no bar of Mon 16 Nov: VUAG." in words
    )
    assert "IITU, " not in words  # held: named apart, not in the plain list


def test_an_order_is_dated_the_session_before_today_on_its_own_venues_calendar(
    tmp_path: Path,
) -> None:
    # the Tuesday after Easter 2027: London was shut from Thursday, New York traded on Monday
    easter, thu = tp._paper(tmp_path, datetime(2027, 3, 30, 8, 5, tzinfo=UTC)), date(2027, 3, 25)
    wed = date(2027, 3, 24)
    for order, saying in (
        (Sale("20270325-x-IITU", IITU, 5, thu), "was not drilled"),  # it may go
        (Sale("20270324-x-IITU", IITU, 5, wed), "is not the session of LSE's next after"),
        (Sale("20270325-x-AAPL", AAPL, 5, thu), "is not the session of US's next after"),
    ):
        with pytest.raises(Refused, match=saying):
            easter.place(order)


@pytest.mark.parametrize(
    ("market", "held", "told"), [(True, 6, "3 shares done"), (False, 9, "0 shares")]
)
def test_a_round_sells_a_third_of_a_desk_holding_at_1r_and_tells_a_refused_one(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, market: bool, held: int, told: str
) -> None:
    """money-take-profit-thirds: the round hands restop its venue's saved bars, the room, the
    step's orders and the session it decided on: a holding closed at +1R (bought 40, stop 36)
    sells a third, dated that session as placing.Paper's own rule wants; one the broker has no
    market for is told in the round's words, and counts in the step's orders (the one cap)."""
    monkeypatch.setattr(day, "trade", lambda *_, **__: ())
    monkeypatch.setattr(rounds, "TRADED", (IITU,))  #: the desk's test line, its tax apart
    flat = Decimal(45)
    bars = (*FLAT_[:-1], Bar(FLAT_[-1].day, flat, flat, flat, flat, VOLUME))
    monday = [Bar(MON.date(), flat, flat, flat, flat, VOLUME)] * market
    broker, bought = Pretend({IITU: (*bars, *monday)}, {}), bars[-3].day
    for on in (bought, MON.date()):
        book.record_rates(tmp_path, on, {"GBP": Decimal(1)})
    broker.open(bought)
    buy = Order(ID, IITU, 9, Decimal(40), Decimal(1), Decimal(36), session=bought)
    book.send(tmp_path, broker, buy, Settings(Decimal(4750)))
    broker.open(MON.date())
    sales: list[Sale] = []
    place = broker.place

    def placed(order: Order | Sale) -> Report:
        sales.append(order)  # type: ignore[arg-type]
        return place(order)

    monkeypatch.setattr(broker, "place", placed)
    step: list[book.Sent] = []
    rounds._round(_desk(tmp_path, IITU=bars)[0], broker, "LSE", MON, step=step)  # type: ignore[arg-type]
    assert book.positions(tmp_path)["IITU"] == held
    words = running_notes.notes(tmp_path)[-1].words
    assert f"{ID}-tp1-d{bars[-1].day:%Y%m%d}, {told}" in words
    assert [s.order_id for s in step] == [s.order_id for s in sales]  #: counted in the cap
    with pytest.raises(Refused, match="was not drilled"):  #: dated as Paper's rule wants
        tp._paper(tmp_path, MON).place(sales[0])
