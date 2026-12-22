"""Go flat when the broker takes a sale and is then silent: the sale is told as gone, never as
not yet asked, no sale goes twice, and every line is flat once the broker answers."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

from desk import book, goflat
from desk.broker import Fill, Pretend, Report
from desk.lines import TRADED
from desk.orders import Order, Sale, Settings
from desk.store import Bar


class SilentAfter(Pretend):
    """A pretend broker that takes each go-flat sale, then does not answer the next ask for its
    fills: the silence go flat meets after the sale has gone."""

    deaf, owed = False, False

    def place(self, order: Order | Sale) -> Report:
        """Take the order; a go-flat sale leaves the next ask for fills unanswered."""
        report = super().place(order)
        self.owed = self.deaf and "goflat" in order.order_id
        return report

    def fills(self) -> tuple[Fill, ...]:
        """Silent once after a go-flat sale, then as the pretend broker answers."""
        if self.owed:
            self.owed = False
            raise TimeoutError("the broker did not answer")
        return super().fills()


def test_go_flat_tells_a_sale_the_broker_took_before_it_went_silent_as_gone_and_sells_every_line(
    tmp_path: Path,
) -> None:
    """PAPER's third-fix halt, 21 Dec 2026: a silence AFTER a sale has gone was taken for one
    before any sale went. Each sale the broker took is told by its own order, none as 'asked
    again'; no sale goes twice, and every line is flat once the broker answers."""
    room, noon = Settings(Decimal(100_000)), datetime(2026, 11, 16, 12, 5, tzinfo=UTC)
    fri, mon = date(2026, 11, 13), date(2026, 11, 16)
    three = [x for x in TRADED if x.venue == "LSE" and x.currency == "GBP"][:3]
    bars = tuple(Bar(d, Decimal(50), Decimal(51), Decimal(49), Decimal(50), 1) for d in (fri, mon))
    broker = SilentAfter(dict.fromkeys(three, bars), {})
    broker.open(fri)
    for x in three:
        buy = Order(f"{fri:%Y%m%d}-t-{x.symbol}", x, 10, Decimal(50), Decimal(1), Decimal(45))
        book.send(tmp_path, broker, buy, room)
    broker.open(mon)
    broker.deaf = True
    (tmp_path / goflat.FLAG).touch()

    said = goflat.step(tmp_path, broker, room, noon)
    sales = [o for o in broker.submitted() if "goflat" in o]
    assert sales, "no sale went on a step whose broker took every order"
    for sale in sales:
        told = [words for words in said if sale.rpartition("-")[2] in words]
        assert any(sale in words for words in told), f"{sale} went and was not told: {told}"
        assert not any("asked again" in words for words in told), f"{sale} gone, unasked: {told}"

    broker.deaf = False
    goflat.step(tmp_path, broker, room, noon)
    assert book.positions(tmp_path) == {}, "shares left held once the broker answered"
    assert sorted(o for o in broker.submitted() if "goflat" in o) == sorted(sales), "a sale twice"


def test_go_flat_says_a_sale_is_unknown_when_the_broker_is_silent_on_its_report_too(
    tmp_path: Path,
) -> None:
    """A silence on the report of a sent sale is told as unknown, never as asked again."""

    class Mute(SilentAfter):
        """Silent on fills and on every report."""

        def report(self, order_id: str) -> Report | None:  # noqa: ARG002 (the pretend ignores it)
            """No answer."""
            raise TimeoutError("the broker did not answer")

    x = next(y for y in TRADED if y.venue == "LSE" and y.currency == "GBP")
    sale = Sale("20261113-goflat-X", x, 10, session=date(2026, 11, 13))
    broker = Mute({}, {})
    broker.deaf = broker.owed = True
    said = goflat._sold(tmp_path, broker, Settings(Decimal(100_000)), sale)
    assert "unknown" in said and "asked again" not in said


class Mute(SilentAfter):
    """A broker that answers nothing to a sale or its report."""

    def place(self, order: Order | Sale) -> Report:
        """Never answers."""
        raise TimeoutError(f"mute on {order.order_id}")

    def report(self, order_id: str) -> Report | None:
        """Never answers."""
        raise TimeoutError(f"mute on {order_id}")


def test_go_flat_stops_asking_a_broker_silent_on_two_sales_and_says_it(tmp_path: Path) -> None:
    """A mute broker is two strikes: the third line is not asked."""
    room, noon = Settings(Decimal(100_000)), datetime(2026, 11, 16, 12, 5, tzinfo=UTC)
    fri, mon = date(2026, 11, 13), date(2026, 11, 16)
    three = [x for x in TRADED if x.venue == "LSE" and x.currency == "GBP"][:3]
    bars = tuple(Bar(d, Decimal(50), Decimal(51), Decimal(49), Decimal(50), 1) for d in (fri, mon))
    ok = Pretend(dict.fromkeys(three, bars), {})
    ok.open(fri)
    for x in three:
        buy = Order(f"{fri:%Y%m%d}-t-{x.symbol}", x, 10, Decimal(50), Decimal(1), Decimal(45))
        book.send(tmp_path, ok, buy, room)
    (tmp_path / goflat.FLAG).touch()
    said = goflat.step(tmp_path, Mute(dict.fromkeys(three, bars), {}), room, noon)
    assert sum(goflat.UNKNOWN in w for w in said) == 2, said
    assert sum("not asked" in w for w in said) == 1, said
