"""No buy while the desk's own records cannot say whether the book has fallen (RB-1014)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import astuple, replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

import pytest
from test_balanced import EVE, FOUR, IDS, LINE, OPEN, RATES, ROOM, SWINGS, _planted
from test_running import _desk

from desk import balanced, book, day, day_parts, gateway, goflat, halt, rounds, running, venues
from desk import watch as looks
from desk.book_parts import add
from desk.broker import Fill, Pretend
from desk.halt import Blocker
from desk.orders import Charges, Order, Settings, stop_under

#: London's sessions up to New Year's Eve, the last before OPEN: New Year's Day is none
DAYS = [d for d in venues.sessions("LSE", date(2026, 12, 1), OPEN) if d < OPEN]
#: one share of a line bought and sold on the first of them, so a record is owed from then on
TRIP = tuple(
    Fill(f"e{n}", f"20261130-rsi2_pullback-IITU{end}", "IITU", n, Decimal(10), DAYS[0])
    for n, end in ((1, ""), (-1, "-sell"))
)
Row = tuple[date, int]


def _keep(root: Path, *rows: Row) -> None:
    free = Charges(*[Decimal(0)] * 5)
    made = [day.Record(d, Decimal(p), free, Decimal(0), (), Decimal(0), 2) for d, p in rows]
    assert add(root / day.RECORDS, day.HEADER, map(day_parts._row, made))


def _root(root: Path, *rows: Row, traded: bool = True) -> Path:
    """A desk's folder that traded on the first day, with these records."""
    root.mkdir()
    if traded:
        book._write(root / book.LEDGER, [book.COLUMNS, *map(astuple, TRIP)])
    if rows:
        _keep(root, *rows)
    for on in (DAYS[0], EVE, OPEN):
        book.record_rates(root, on, RATES)
    return root


def _round(root: Path, held: dict[str, int] | None = None) -> tuple[Pretend, list[book.Sent]]:
    """The four-line holding's round at the year's first open, these shares bought the eve."""
    prices, sent = _planted(), list[book.Sent]()
    broker = Pretend(prices, {})
    broker.open(EVE)
    for symbol, shares in (held or {}).items():
        line = LINE[symbol]
        at = next(b.close for b in prices[line] if b.day == EVE)
        name, stop = f"20261230-balanced-{symbol}", stop_under(line, at)
        order = Order(name, line, shares, at, RATES[line.currency], stop, session=EVE)
        assert book.send(root, broker, order, Settings(ROOM.capital * 10)).filled == shares
    broker.open(OPEN)
    saved = {line: [b for b in bars if b.day < OPEN] for line, bars in prices.items()}
    balanced.trade(root, broker, (OPEN, None), saved, RATES, sent, ROOM)
    return broker, sent


@pytest.fixture(autouse=True)
def _swings(monkeypatch: pytest.MonkeyPatch) -> None:
    for symbol, swing in zip(FOUR, (0.15, 0.2, 0.2, 0.25), strict=True):
        monkeypatch.setitem(SWINGS, symbol, swing)  #: no line past the one-market cap


def test_day_parts_lets_no_buy_go_while_a_past_sessions_record_is_owed(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    flat: list[Row] = [(d, 0) for d in DAYS]
    fell: list[Row] = [(DAYS[0], 50_000), *flat[1:-1]]  #: the eve, the day it fell, not on it
    #: what is on record is enough: no fall, and each of the four is bought as before
    for what, rows, traded in (
        ("whole", flat, True),
        ("a desk that never traded", [], False),
    ):
        broker, sent = _round(_root(tmp_path / what, *rows, traded=traded))
        assert [s.order_id for s in sent if s.filled] == list(IDS.values()), f"{what}: {sent}"
    #: what is not: each buy is refused by its name, the day that is wanting said with it
    went = dict[str, tuple[str, ...]]()
    for what, rows, named in (
        ("no records at all", [], DAYS[0]),
        ("records that stop before the fall", fell, EVE),
    ):
        root = _root(tmp_path / what, *rows)
        broker, sent = _round(root)
        went[what] = broker.submitted()
        if not went[what]:
            listed = {b.order_id: b.reason for b in halt.morning(root, OPEN)[Blocker.GATE]}
            assert set(listed) == set(IDS.values()), f"{what}: {listed}"
            assert all(i in r and str(named) in r for i, r in listed.items()), listed
            assert "2027-01-01" not in str(listed), "New Year's Day is no session: none is owed"
            assert str(OPEN) not in str(listed), "today's own record is not owed yet"
    assert went == dict.fromkeys(went, ()), "bought while a fall could be unrecorded"
    #: nor does his release of a fall lift it: only the record does
    (root / day_parts.FALL_RELEASE).write_text(f"{OPEN}", "utf-8")
    broker, sent = _round(root)
    assert broker.submitted() == () and len(sent) == 4, sent
    assert all("no record" in str(s.reason) and str(EVE) in str(s.reason) for s in sent), sent
    #: a sale is never held by it: a line far over its aim is cut at the month's first session
    root = _root(tmp_path / "month", *fell)
    _, answers = _round(root, {"VUAG": 1_500, "SGLN": 50})
    shares = book.positions(root)
    assert 0 < shares["VUAG"] < 1_500 and shares["SGLN"] == 50, answers
    #: a session of one market alone is owed too: New York's on London's Boxing Day holiday, and
    #: London's on New York's Independence Day one
    for kept, alone, on in (
        (date(2026, 12, 24), date(2026, 12, 28), date(2026, 12, 29)),
        (date(2026, 7, 2), date(2026, 7, 3), date(2026, 7, 6)),
    ):
        root = _root(tmp_path / f"{alone}", (kept, 0))
        said = day_parts.restart(root, ROOM, on, {})
        assert isinstance(said, str) and said.endswith(f"no record yet for {alone}"), said
    _late_start(monkeypatch, tmp_path)


def _late_start(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """The step itself: its London round goes before the record that is owed, so it buys none of
    the four; the record is made in that step all the same, and a round after it buys."""
    root = _root(tmp_path / "late", *[(d, 0) for d in DAYS[:-1]])
    plain = _desk(root)[0]
    prices = {line: bars for line, bars in _planted().items() if line.symbol in FOUR}
    broker = Pretend(prices, {})
    broker.open(OPEN)

    def before(on: date) -> tuple[dict[object, object], set[str]]:
        return {line: [b for b in bars if b.day < on] for line, bars in prices.items()}, set()

    desk = replace(plain, room=ROOM, rates=lambda _: RATES, held=before)  # type: ignore[arg-type]
    (root / balanced.BALANCED_SWITCH).write_text(" ".join(FOUR), "utf-8")
    now = venues.hours("LSE", OPEN).open + timedelta(hours=2)
    seen, ready = looks.Look(now, (), {}), gateway.Known(gateway.State.READY, "ready")
    monkeypatch.setattr(gateway, "known", Mock(return_value=ready))
    monkeypatch.setattr(looks, "look", Mock(return_value=seen))
    monkeypatch.setattr(goflat, "step", Mock(return_value=()))
    for name, answer in (("_listed", {}), ("_collect", None), ("_stand", None), ("_clean", True)):
        monkeypatch.setattr(running, name, Mock(return_value=answer))
    monkeypatch.setattr(running, "_say", Mock())
    monkeypatch.setattr(running, "_paper", Mock(return_value=broker))
    asked: list[tuple[date, tuple[str, ...]]] = []
    real: Callable[..., None] = rounds._round

    def round_(*args: object, **named: object) -> None:
        real(*args, **named)
        asked.append((day.records(root)[-1].day, broker.submitted()))

    monkeypatch.setattr(rounds, "_round", round_)
    assert running._owed(desk, now) == [EVE], "the step owes the record the rule asks for"
    running.step(desk, now)
    assert asked == [(DAYS[-2], ())], f"bought before {EVE} was on record: {asked}"
    listed = halt.morning(root, OPEN)[Blocker.GATE]
    assert {b.order_id for b in listed if str(EVE) in b.reason} >= set(IDS.values()), listed
    made = day.records(root)[-1]
    assert (made.day, made.profit) == (EVE, Decimal(0)), "the record owed is still made"
    rounds._round(desk, broker, "LSE", now + timedelta(minutes=5))  # type: ignore[arg-type]
    assert set(IDS.values()) <= set(broker.submitted()), "on record with no fall: it buys"
