"""simcity: a rehearsed buy is judged by the open risk of the moment it met the gate."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest
from test_simcity import BRIEF, MARKET, RATES, ROOM, WIDE

from desk import book, book_fills, book_parts2, orders, simcity, strategy
from desk.lines import TRADED

CAP = "no buy takes the book past the open risk cap"


def _due(root: Path, order: orders.Order, counted: Mapping[str, object]) -> tuple[Decimal, Decimal]:
    """The pounds at risk with the buy: each held line from the price the desk itself last paid
    down to the stop now kept, alone, and then with the gate's own count where that is more."""
    buys = [f for f in book.fills(root) if f.quantity > 0]
    shares = book_fills.side(root, book.positions(root), order.order_id)
    kept = book_parts2.levels(root)
    alone = both = order.quantity * (order.price - order.stop) * order.fx
    for symbol, pounds in counted.items():
        assert isinstance(pounds, Decimal), f"{symbol} has no rate: {pounds}"
        line = [f for f in buys if f.symbol == symbol]
        paid = Decimal(0)
        if own := [f for f in line if "-stranger-" not in f.order_id]:
            stop = [kept[i] for f in line if (i := f"{f.order_id}-stop") in kept][-1]
            each = (own[-1].price - stop) * kept[f"{own[-1].order_id}-fx"]
            paid = max(shares[symbol] * each, Decimal(0))
        alone, both = alone + paid, both + max(paid, pounds)
    return alone, both


def _lived(root: Path, seed: int, cap: Decimal) -> tuple[bool, Decimal, Decimal]:
    """One world lived by a desk whose gate lets every buy past the open risk cap: whether the
    night found the cap kept, and the most pounds at risk as a filled buy met the gate (_due)."""
    asked = dict[str, tuple[Decimal, Decimal]]()

    def forgets(order: orders.Order, _: object, counted: Mapping[str, object] | None) -> None:
        if counted is not None:
            asked[order.order_id] = _due(root, order, counted)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(orders, "_within_open_risk", forgets)
        room = replace(WIDE, open_risk=cap / ROOM.capital)
        world = simcity.live_world(root, BRIEF, room, RATES, seed)
    assert not world.died and not world.stopped, world
    filled = {f.order_id for f in book.fills(root) if f.quantity > 0}
    alone, both = zip(*(due for name, due in asked.items() if name in filled), strict=True)
    return world.kept[CAP], max(alone), max(both)


def test_the_night_counts_open_risk_as_it_stood_when_each_buy_met_the_gate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """World 9: shares a stranger left stand in the count. World 19: the stops were raised after
    the buy, a stranger's cheaper buy lay on a held line, and the gate's own count is lost."""
    monkeypatch.setattr(book_parts2, "TRADED", (*TRADED, *MARKET))
    five = strategy.STRATEGIES  #: under other names their stops trail, as test_simcity's do
    monkeypatch.setattr(strategy, "STRATEGIES", {f"twin_{n}": rule for n, rule in five.items()})
    most = _lived(tmp_path / "nine", 9, ROOM.capital)[2]
    assert _lived(tmp_path / "nine-at", 9, most)[0], "a book exactly at the cap is called past it"
    silent = {"a stranger's shares": _lived(tmp_path / "nine-past", 9, most - 1)[0]}
    most = _lived(tmp_path / "nineteen", 19, ROOM.capital)[1]
    monkeypatch.setattr(book, "at_risk", lambda *_: {})
    silent["a stop raised later"] = _lived(tmp_path / "nineteen-past", 19, most - 1)[0]
    assert not any(silent.values()), f"a buy one pound past the cap was not named: {silent}"
