"""A month-end re-set of the four-line holding that the round's order cap carried is owed on the
days after, until shares of it are done or its aim is met (RB-1253)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest
import test_balanced_first_day as first_day
from test_balanced import FOUR, RATES, ROOM, quiet
from test_balanced_first_day import EVE, FIRST, LINE, NEXT

from desk import balanced, book, halt, paper, rounds
from desk.broker import Pretend
from desk.halt import Blocker
from desk.orders import Order, Sale, Settings, stop_under
from desk.running_notes import Desk
from desk.store import Bar

THIRD = date(2027, 1, 6)
SPENT = [book.Sent(f"{EVE:%Y%m%d}-other{n}-ISF", 1, None) for n in range(paper.MAX_ORDERS)]


def _morning(desk: Desk, broker: Pretend, on: date, full: bool) -> list[str]:
    """London's first round of the day, the step's orders all spent before it where `full`: the
    lines the holding gave the broker, in order; the book is the broker's, every share stopped."""
    broker.open(on)
    quiet(desk.root, on)
    before = len(broker.submitted())
    now = datetime(on.year, on.month, on.day, 8, 5, tzinfo=UTC)
    step = list(SPENT) if full else []
    rounds._round(desk, broker, "LSE", now, step=step)  # type: ignore[arg-type] # the pretend one
    held = book.positions(desk.root)
    assert held == dict(broker.holdings()) == dict(broker.stops())
    return [i.split("-")[2] for i in broker.submitted()[before:]]


@pytest.mark.parametrize(
    ("full", "met", "went"),
    [
        ((True, False, False), False, [[], [*FOUR], []]),
        ((True, True, False), False, [[], [], [*FOUR]]),
        ((True, False, False), True, [[], ["SGLN", "CMOD", "IDTL"], []]),
        ((False, False, False), False, [[*FOUR], [], []]),
    ],
)
def test_a_month_end_re_set_the_cap_carried_is_sent_the_next_day_once_while_off_its_aim(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    full: tuple[bool, ...],
    met: bool,
    went: list[list[str]],
) -> None:
    """VUAG a third over its aim and SGLN a fifth under, CMOD and IDTL not yet held. met: the
    shares over are sold another way after the first session, so that sale is owed no more."""
    plain = first_day._prices()
    flat = {ln: [*s, Bar(THIRD, *(s[-1].close,) * 4, 10**7)] for ln, s in plain.items()}
    monkeypatch.setattr(first_day, "_prices", lambda: flat)
    desk, broker = first_day._begun(tmp_path / "desk", False)
    broker._faults.clear()
    saved = desk.held(FIRST)[0]
    aims = balanced._aims(desk.root, saved, RATES, (FIRST, EVE), ROOM, {}, every=True)
    assert isinstance(aims, dict), aims
    for symbol, part in (("VUAG", "1.3"), ("SGLN", "0.8")):
        line, shares = LINE[symbol], int(aims[symbol][0] * Decimal(part))
        at, fx = saved[line][-1].close, RATES[line.currency]
        name = f"20261230-balanced-{symbol}"
        order = Order(name, line, shares, at, fx, stop_under(line, at), session=EVE)
        assert book.send(desk.root, broker, order, Settings(ROOM.capital * 20)).filled == shares

    got = [_morning(desk, broker, FIRST, full[0])]
    if full[0]:
        listed = {b.order_id for b in halt.morning(desk.root, FIRST)[Blocker.CARRIED]}
        assert f"{EVE:%Y%m%d}-balanced-VUAG" in listed, "the sale was carried"
    if met:
        over = book.positions(desk.root)["VUAG"] - aims["VUAG"][0]
        cut = Sale(f"{EVE:%Y%m%d}-rsi2_pullback-VUAG", LINE["VUAG"], over, session=EVE)
        assert book.send(desk.root, broker, cut, ROOM).filled == over
    got += [_morning(desk, broker, on, f) for on, f in zip((NEXT, THIRD), full[1:], strict=True)]
    assert got == went
    held = book.positions(desk.root)
    assert held["VUAG"] == aims["VUAG"][0], "sold down to its aim, no share twice"
    worth = {s: saved[LINE[s]][-1].close * RATES[LINE[s].currency] for s in FOUR}
    assert sum(held[s] * worth[s] for s in FOUR) <= sum(p for _, p in aims.values())
