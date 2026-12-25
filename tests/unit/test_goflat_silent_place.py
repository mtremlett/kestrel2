"""Go flat when one sale's place goes silent and the send path pulls the kill switch: every
held line is named, the silent one as possibly sent, and go flat returns."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

from desk import book, goflat, halt
from desk.broker import Pretend, Report
from desk.lines import TRADED
from desk.orders import Order, Sale, Settings
from desk.store import Bar


class SilentPlace(Pretend):
    """A pretend broker whose first go-flat sale is never answered at its place."""

    deaf, places = False, 0

    def place(self, order: Order | Sale) -> Report:
        """Silent on the first go-flat sale once deaf, else as the pretend broker answers."""
        if "goflat" in order.order_id:
            self.places += 1
            if self.deaf and self.places == 1:
                raise TimeoutError("the broker did not answer the place")
        return super().place(order)


def test_go_flat_names_every_line_when_one_sales_place_goes_silent_and_the_step_goes_on(
    tmp_path: Path,
) -> None:
    """his-2026-12-19: one silent place pulls the kill switch; go flat still names every line and
    returns, buying halted, the switch on, one sale sent and none past the switch."""
    room, noon = Settings(Decimal(100_000)), datetime(2026, 11, 16, 12, 5, tzinfo=UTC)
    fri, mon = date(2026, 11, 13), date(2026, 11, 16)
    three = [x for x in TRADED if x.venue == "LSE" and x.currency == "GBP"][:3]
    bars = tuple(Bar(d, Decimal(50), Decimal(51), Decimal(49), Decimal(50), 1) for d in (fri, mon))
    broker = SilentPlace(dict.fromkeys(three, bars), {})
    broker.open(fri)
    for x in three:
        buy = Order(f"{fri:%Y%m%d}-t-{x.symbol}", x, 10, Decimal(50), Decimal(1), Decimal(45))
        book.send(tmp_path, broker, buy, room)
    broker.open(mon)
    broker.deaf = True
    (tmp_path / goflat.FLAG).touch()

    said = goflat.step(tmp_path, broker, room, noon)
    for name in sorted(x.symbol for x in three):
        assert (
            sum(w.split(":")[0].endswith(f"-{name}") for w in said) == 1
        ), f"{name} not named once in {said}"
    assert sum(goflat.UNKNOWN in words for words in said) == 1, said
    assert broker.places == 1, "a sale went past the kill switch"
    assert book.killed(tmp_path) is not None
    assert goflat.called(tmp_path) is not None
    assert any(h.by == goflat.BY for h in halt.in_force(tmp_path))
