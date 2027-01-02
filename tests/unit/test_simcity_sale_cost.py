"""simcity: every closed trade of a rehearsed life is held to the cost model, its sale's too."""

from __future__ import annotations

import sys
from collections.abc import Callable
from decimal import Decimal
from pathlib import Path

import pytest
from test_simcity import RATES, ROOM, SHORT

from desk import book, book_fills, book_parts2, orders, simcity, simcity_world
from desk.simcity_census import Census

sys.path.insert(0, str(Path(__file__).parents[1] / "scenes"))  #: the scenes' rehearsal data
from rehearsal import LINES, SESSIONS  # noqa: E402  the path above comes first

Legs = Callable[[str, int], orders.Leg]


def _judged(root: Path, patch: pytest.MonkeyPatch, legs: Legs, *, stopped: bool) -> list[bool]:
    """What the reckoning says of the costs of a line bought, then sold in two parts by its rule
    or whole by its stop, on a book that takes each fill for the leg `legs` says."""
    root.mkdir()
    patch.setattr(simcity_world, "FAULTY", 10**9)
    life = simcity._Life(root, SHORT, ROOM, RATES, 0, Census(simcity.PATH))
    line, (first, second) = LINES[0], SESSIONS[1:3]
    for day in (first, second):
        book.record_rates(root, day, RATES)
    life.pretend.open(first)
    name = f"{first:%Y%m%d}-rsi2_pullback-{line.symbol}"
    buy = orders.Order(name, line, 9, Decimal(50), Decimal(1), Decimal(1))
    book_parts2.rest(root, buy)
    life.pretend.place(buy)
    life.pretend.open(second)
    if stopped:  #: a stop far over the market sells at once, at the day's open
        life.pretend.restop(line.symbol, Decimal(10_000))
    else:
        for part, shares in (("rsi2_pullback", 4), ("rsi2_later", 5)):
            sale = f"{second:%Y%m%d}-{part}-{line.symbol}"
            life.pretend.place(orders.Sale(sale, line, shares))
    book.collect(root, life.pretend)
    patch.setattr(simcity, "_sessions", lambda _: ())  #: the days are planted: only judged here
    patch.setattr(book_fills, "leg_of", legs)
    simcity._live(life)
    life.census.now(None)  #: its watch on the calls ends with the life
    assert life.trips == (1 if stopped else 2), "the planted trade did not close"
    return [kept for words, kept in life.kept.items() if "cost model" in words]


def test_a_closed_trade_charged_less_than_the_cost_model_for_its_sale_breaks_a_promise(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A stop's sale booked at a plain sale's cost, and a plain sale at a buy's, are each named;
    a trade sold whole by its stop, or in two parts by its rule, at the right cost is not."""

    def plain(order_id: str, shares: int) -> orders.Leg:
        """Every sale taken for one at the market: a stop's dearer slip is lost."""
        return orders.leg_of(order_id.removesuffix("-stop"), shares)

    def bought(*_: object) -> orders.Leg:
        """Every fill taken for a buy: a sale's own fees are lost."""
        return orders.Leg.BUY

    cheap = _judged(tmp_path / "stop", monkeypatch, plain, stopped=True)
    assert cheap == [False], f"a stop's sale charged as a plain one was not named: {cheap}"
    assert _judged(tmp_path / "sale", monkeypatch, bought, stopped=False) == [False]
    assert _judged(tmp_path / "right", monkeypatch, orders.leg_of, stopped=True) == [True]
    assert _judged(tmp_path / "parts", monkeypatch, orders.leg_of, stopped=False) == [True]
