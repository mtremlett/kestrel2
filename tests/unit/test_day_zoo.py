"""day_zoo: the zoo's daily round sells and yields the zoo's own shares of a line, never the
desk's (zoo-own-side-sale)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from desk import book, day_zoo, intraday
from desk.broker import Pretend
from desk.lines import Line
from desk.orders import ZOO_DAY, Order, Settings
from desk.store import Bar
from desk.strategy import Action, Decision

MON, TUE, LINE = date(2025, 11, 10), date(2025, 11, 11), Line("A", "LSE", "GBP", 1)
P = Decimal(50)
BARS = {LINE: tuple(Bar(d, P, P, P, P, 10**7) for d in (MON, TUE))}


class _Out:
    """Never in the market: what it holds, it sells."""

    def step(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002  # a double: it reads nothing
        return False


def test_a_zoo_sale_of_a_line_the_desk_holds_sells_only_the_zoos_share(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The desk holds ten of A and the zoo one: the zoo rule's own sale, and its yield to a desk
    rule's buy, each sell the zoo's one share (book.side), never all eleven held; the desk's ten
    and its stop are untouched."""
    monkeypatch.setattr(intraday, "ZOO_DAILY", {"zoo_out": _Out})
    monkeypatch.setattr(intraday, "zoo_lines", lambda: (LINE,))
    left = []
    for n in range(2):
        root, broker, sent = tmp_path / str(n), Pretend(BARS, {}), list[book.Sent]()
        broker.open(MON)
        for oid, shares, room in (("desk", 10, Settings(Decimal(10_000))), ("zoo_out", 1, ZOO_DAY)):
            order = Order(f"20251110-{oid}-A", LINE, shares, *map(Decimal, (50, 1, 45)))
            assert book.send(root, broker, order, room).filled == shares
        broker.open(TUE)
        if n == 0:  #: the zoo rule's own sale
            day_zoo._zoo(root, broker, TUE, None, {"A": LINE}, BARS, {"GBP": Decimal(1)}, sent)
        else:  #: the zoo yields A to a desk rule's buy
            wanted = [Decision("desk", "A", TUE, Action.BUY)]
            day_zoo._yields(root, broker, ZOO_DAY, (TUE, None), wanted, BARS, sent)
        left.append(([(s.order_id, s.filled) for s in sent], book.positions(root), broker.sides()))
    assert left == [([("20251111-zoo_out-A", 1)], {"A": 10}, ((("A", 10),), ()))] * 2
