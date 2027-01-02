"""The holding buys nothing after a record with no profit, and no buy of its is lost (RB-1014)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest
import test_balanced_first_day as first_day
from test_balanced import FOUR, RATES, ROOM
from test_balanced_first_day import EVE, FIRST, LINE, NEXT

from desk import balanced, book, day, day_parts, halt, rounds
from desk.book_parts import add
from desk.broker import Pretend
from desk.halt import Blocker
from desk.orders import Charges, Order, Settings, stop_under
from desk.running_notes import Desk
from desk.store import Bar

THIRD = date(2027, 1, 6)
LATER = ["SGLN", "CMOD", "IDTL"]  #: the top-up, then the two lines not yet held


def _keep(root: Path, on: date, kind: str) -> None:
    """The day's record: a quiet one, one with no profit, or one blank for the zoo's side alone."""
    nil, free = Decimal(0), Charges(*[Decimal(0)] * 5)
    profit, off = (nil, ()) if kind == "good" else (None, ("ISF",))
    own = nil if kind == "zoo" else None
    made = day.Record(on, profit, free, nil, off, nil, 0, own=own)
    assert add(root / day.RECORDS, day.HEADER, [day_parts._row(made)])


def _morning(desk: Desk, broker: Pretend, on: date) -> list[str]:
    """London's first round of the day: the lines the holding gave the broker, in order."""
    broker.open(on)
    before = len(broker.submitted())
    now = datetime(on.year, on.month, on.day, 8, 5, tzinfo=UTC)
    rounds._round(desk, broker, "LSE", now, step=[])  # type: ignore[arg-type] # the pretend one
    held = book.positions(desk.root)
    assert held == dict(broker.holdings()) == dict(broker.stops())
    return [i.split("-")[2] for i in broker.submitted()[before:]]


@pytest.mark.parametrize(
    ("held", "records", "went"),
    [
        (True, ("good", "good", "good"), [[*FOUR], [], []]),
        (True, ("blank", "good", "good"), [["VUAG"], LATER, []]),
        (True, ("blank", "blank", "good"), [["VUAG"], [], LATER]),
        (True, ("zoo", "good", "good"), [[*FOUR], [], []]),
        (True, ("late", "good", "good"), [["VUAG"], LATER, []]),
        (False, ("blank", "good", "good"), [[], [*FOUR], []]),
        (False, ("blank", "blank", "good"), [[], [], [*FOUR]]),
    ],
)
def test_balanced_buys_wait_for_a_record_with_a_profit_and_none_is_lost(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    held: bool,
    records: tuple[str, ...],
    went: list[list[str]],
) -> None:
    """Three mornings, each after the named record of the session before (late: made only after the
    round). held: VUAG a third over its aim, SGLN a fifth under, CMOD and IDTL not yet held."""
    plain = first_day._prices()
    flat = {ln: [*s, Bar(THIRD, *(s[-1].close,) * 4, 10**7)] for ln, s in plain.items()}
    monkeypatch.setattr(first_day, "_prices", lambda: flat)
    desk, broker = first_day._begun(tmp_path / "desk", False)
    broker._faults.clear()
    saved = desk.held(FIRST)[0]
    aims = balanced._aims(desk.root, saved, RATES, (FIRST, EVE), ROOM, {}, every=True)
    assert isinstance(aims, dict), aims
    for symbol, part in (("VUAG", "1.3"), ("SGLN", "0.8")) if held else ():
        line, shares = LINE[symbol], int(aims[symbol][0] * Decimal(part))
        at, fx = saved[line][-1].close, RATES[line.currency]
        name = f"20261230-balanced-{symbol}"
        order = Order(name, line, shares, at, fx, stop_under(line, at), session=EVE)
        assert book.send(desk.root, broker, order, Settings(ROOM.capital * 20)).filled == shares

    got = list[list[str]]()
    for on, before, kind in zip((FIRST, NEXT, THIRD), (EVE, FIRST, NEXT), records, strict=True):
        if kind != "late":
            _keep(desk.root, before, kind)
        got.append(_morning(desk, broker, on))
        if kind == "late":
            _keep(desk.root, before, "good")
        if kind != "blank":
            continue
        gate = halt.morning(desk.root, on).get(Blocker.GATE, ())
        listed = {b.order_id.split("-")[2]: b.reason for b in gate if "-balanced-" in b.order_id}
        assert set(LATER) - {"SGLN"} <= set(listed), f"bought after a blank record: {got}"
        assert all(f"{before}" in r and "no profit" in r for r in listed.values()), listed
    assert got == went, f"{records}: {got}"
