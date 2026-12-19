"""broker: fills at the open under its own ids, a stop left resting, every fault stated."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from desk.broker import Crash, Disconnected, Fault, Fill, Pretend, Restopping, across_sides
from desk.lines import Line
from desk.orders import Order, Sale
from desk.store import Bar

A, B = Line("A", "LSE", "GBP", 1), Line("B", "US", "USD", 1)
MON, TUE, WED = date(2025, 11, 10), date(2025, 11, 11), date(2025, 11, 12)


#: Each day: its open, then its low; high and close a pound over the open. B has no Tuesday.
DAYS = {A: ((MON, 50, 49), (TUE, 48, 44), (WED, 40, 39)), B: ((MON, 20, 19), (WED, 18, 17))}
ARCHIVE = {
    line: tuple(Bar(d, Decimal(o), c := Decimal(o + 1), Decimal(lo), c, 1) for d, o, lo in x)
    for line, x in DAYS.items()
}


def _order(order_id: str, line: Line = A, quantity: int = 10, stop: str = "45") -> Order:
    return Order(order_id, line, quantity, Decimal(50), Decimal(1), Decimal(stop))


def _broker(faults: dict[str, Fault] | None = None, *orders: Order) -> Pretend:
    broker = Pretend(ARCHIVE, faults or {})
    broker.open(MON)
    for order in orders:
        broker.place(order)
    return broker


def test_a_buy_fills_at_the_open_under_the_brokers_id_and_leaves_its_stop() -> None:
    broker = _broker()
    report, second = (broker.place(o) for o in (_order("o-1"), _order("o-2", B, 3, "15")))
    (fill,), (other,) = report.fills, second.fills
    assert report.reason is None and fill == Fill(
        fill.execution_id, "o-1", "A", 10, Decimal(50), MON
    )
    assert fill.execution_id not in {"o-1", other.execution_id} and broker.fills() == (fill, other)
    assert broker.holdings() == (("A", 10), ("B", 3)) == broker.stops(), "an entry: name, shares"
    assert broker.resting_stops() == {"A": (10, Decimal(45)), "B": (3, Decimal(15))}
    assert broker.report("o-9") is None
    assert broker.report("o-1") == report and broker.place(_order("o-3", A, 5, "47")).reason is None
    assert broker.resting_stops()["A"] == (15, Decimal(47)), "one stop covers the whole line"
    again = _broker(None, _order("o-1"), _order("o-2", B, 3, "15"), _order("o-3", A, 5, "47"))
    assert again.fills() == broker.fills(), "the same orders gave other fills"


def test_a_limit_order_fills_at_its_price_rests_short_of_it_and_is_cancelled() -> None:
    broker = _broker()  # Monday: A opens 50, low 49, high 51
    buy = broker.place(replace(_order("l-1"), limit=Decimal(49)))
    assert [(f.price, f.quantity) for f in buy.fills] == [(Decimal(49), 10)]
    rest = broker.place(replace(_order("l-2"), limit=Decimal(48)))
    assert rest.fills == () and rest.reason and "working" in rest.reason
    assert broker.working() == ("l-2",) and broker.holdings() == (("A", 10),)
    sold = broker.place(Sale("l-3", A, 4, limit=Decimal(51)))
    assert [(f.price, f.quantity) for f in sold.fills] == [(Decimal(51), -4)]
    assert broker.place(Sale("l-4", A, 1, limit=Decimal(52))).fills == ()
    assert broker.cancel() == ("l-2", "l-4") and broker.working() == ()
    report = broker.report("l-2")
    assert report is not None and report.reason and "cancelled" in report.reason


def test_each_fault_is_stated_and_hits_only_the_symbols_first_order() -> None:
    broker = _broker({"A": Fault.REJECT, "B": Fault.PARTIAL})
    rejected, partial = broker.place(_order("o-1")), broker.place(_order("o-2", B, 9, "15"))
    assert rejected.fills == () and rejected.reason and partial.reason
    assert broker.holdings() == (("B", 4),) and broker.resting_stops() == {"B": (4, Decimal(15))}
    assert broker.place(_order("o-3")).reason is None, "a fault outlived the first order"
    broker = _broker({"A": Fault.DISCONNECT})
    with pytest.raises(Disconnected, match="o-1"):
        broker.place(_order("o-1"))
    assert broker.place(_order("o-1")).reason is None and broker.submitted() == ("o-1",)
    broker = Pretend(ARCHIVE, {"A": Fault.CRASH})  #: a fault waits for an order that meets a market
    assert broker.place(_order("o-0")).reason, "it filled before the market opened"
    broker.open(MON)
    with pytest.raises(Crash):
        broker.place(_order("o-1"))
    repeat = broker.place(_order("o-1"))  #: a repeated id is taken as a new order, as IBKR did
    assert repeat.reason is None and broker.submitted() == ("o-0", "o-1", "o-1")
    assert broker.holdings() == (("A", 20),) and broker.report("o-1") == repeat
    with pytest.raises(ValueError, match="Z"):
        Pretend(ARCHIVE, {"Z": Fault.REJECT})


def test_a_stop_sells_at_its_level_or_a_gapped_open_even_on_the_day_of_its_buy() -> None:
    broker = _broker(None, _order("o-1", A, 10, "45"), _order("o-2", B, 3, "18.5"))
    broker.open(TUE)
    (sold,) = broker.fills()[2:]  #: B has no market on Tuesday: its stop waits, and no buy fills
    assert (sold.order_id, sold.quantity, sold.price) == ("o-1-stop", -10, Decimal(45))
    assert broker.place(_order("o-4", B, 3, "15")).reason and broker.holdings() == (("B", 3),)
    assert broker.place(_order("o-3", stop="47")).reason is None
    assert broker.holdings() == (("B", 3),) and broker.stops() == (("B", 3),)
    broker.open(WED)
    assert broker.holdings() == () == broker.stops() and broker.fills()[-1].price == 18
    broker.inject("B", 7)
    assert (broker.holdings(), broker.stops(), len(broker.fills())) == ((("B", 7),), (), 6)
    with pytest.raises(ValueError, match="2025-11-11"):
        broker.open(TUE)
    with pytest.raises(ValueError, match="A: no stop"):
        broker.cancel_stop("A")


def test_a_lost_stop_is_put_back_at_its_level_for_the_shares_held() -> None:
    broker = _broker(None, _order("o-1", A, 10, "45"))
    broker.cancel_stop("A")
    broker.put_stop_back("A", Decimal(45))
    assert broker.resting_stops() == {"A": (10, Decimal(45))}
    with pytest.raises(ValueError, match="A: a stop already rests"):
        broker.put_stop_back("A", Decimal(44))
    with pytest.raises(ValueError, match="B: no shares held"):
        broker.put_stop_back("B", Decimal(15))
    broker.open(TUE)  #: the put-back stop works: Tuesday falls through 45
    assert broker.holdings() == () and broker.fills()[-1].price == Decimal(45)


def test_a_sale_fills_at_the_open_and_takes_its_shares_off_the_lines_stop() -> None:
    broker = _broker({"A": Fault.PARTIAL}, _order("o-1", B, 3, "15"), _order("o-2", A, 20))
    (fill,) = broker.place(Sale("s-1", A, 4)).fills  #: the fault was the buy's: half of 20
    assert (fill.quantity, fill.price, fill.day) == (-4, Decimal(50), MON)
    assert broker.holdings() == (("A", 6), ("B", 3)) == broker.stops()
    assert broker.resting_stops()["A"] == (6, Decimal(45))
    assert broker.place(Sale("s-2", A, 6)).reason is None and broker.holdings() == (("B", 3),)
    broker.open(TUE)  #: A's day falls through 45: no stop is left to sell what was sold
    assert len(broker.fills()) == 4 and broker.resting_stops() == {"B": (3, Decimal(15))}


def test_a_sale_of_shares_beside_the_stop_leaves_the_stop_on_the_shares_it_guards() -> None:
    broker = _broker(None, _order("o-1", A, 10, "45"))
    broker.inject("A", 5)  #: 5 bought by hand beside the stop's 10, as IBKR keeps them apart
    assert broker.place(Sale("s-1", A, 5)).reason is None
    assert broker.holdings() == (("A", 10),) and broker.resting_stops()["A"] == (10, Decimal(45))
    broker.place(Sale("s-2", A, 4))  #: a sale into the stop's own shares shrinks it, as before
    assert broker.resting_stops()["A"] == (6, Decimal(45))


def test_an_order_left_working_fills_at_its_next_market_unless_cancelled_and_stops_stay() -> None:
    left, killed = (_broker({"B": Fault.STRAND}, _order("o-1")) for _ in range(2))
    for broker in (left, killed):
        with pytest.raises(Crash):  #: the desk died; the broker has the order, unfilled
            broker.place(_order("o-2", B, 3, "15"))
        working = broker.report("o-2")
        assert working and working.fills == () and "working" in str(working.reason)
        assert broker.stops() == (("A", 10),), "a working buy's stop protects nothing yet"
    assert killed.working() == ("o-2",) == killed.cancel(), "the order left working, named"
    assert killed.cancel() == () == killed.working(), "named once, then none left"
    assert "cancelled" in str(killed.report("o-2")) and killed.stops() == (("A", 10),)
    for broker in (left, killed):
        broker.open(TUE)  #: no market in B: it works on; A's stop sells, cancelled or not
        assert broker.holdings() == () and broker.fills()[-1].order_id == "o-1-stop"
        broker.open(WED)
    assert left.holdings() == (("B", 3),) and left.resting_stops() == {"B": (3, Decimal(15))}
    filled = left.report("o-2")
    assert filled and filled.reason is None and filled.fills[0].price == 18 and left.cancel() == ()
    assert killed.holdings() == () and len(killed.fills()) == 2, "a cancelled order filled"


def test_the_zoos_stop_and_the_desks_stop_on_one_ticker_rest_apart() -> None:
    zoo = _order("20251110-zoo_x-A", A, 1, "40")
    broker = _broker(None, _order("20251110-s-A", A, 10, "45"), zoo)
    assert broker.resting_stops() == {"A": (10, Decimal(45))}
    assert broker.resting_stops(zoo=True) == {"A": (1, Decimal(40))}
    assert broker.stops() == (("A", 11),), "one line's two sides are one entry"
    two = across_sides([[("A", 2), ("A", 3)], [("A", 1)]])
    assert two == (("A", 2), ("A", 3), ("A", 1)), "a side's own two stops on one line stay two"
    broker.restop("A", Decimal(46), zoo=True)
    broker.cancel_stop("A", zoo=True)
    assert broker.resting_stops() == {"A": (10, Decimal(45))} and not broker.resting_stops(True)
    broker.put_stop_back("A", Decimal(40), zoo=True)
    assert broker.resting_stops(True) == {"A": (1, Decimal(40))}
    broker.place(Sale("20251110-zoo_x-A-s", A, 1))
    assert not broker.resting_stops(True) and broker.resting_stops()["A"] == (10, Decimal(45))
    broker.cancel_stop("A")
    with pytest.raises(ValueError, match="A: no stop rests to be moved"):
        broker.restop("A", Decimal(46))


def test_every_restopping_broker_moves_one_sides_stop_alone() -> None:
    broker: Restopping = _broker(
        None, _order("20251110-s-A", A, 10, "45"), _order("20251110-zoo_x-A", A, 1, "40")
    )
    broker.restop("A", Decimal(46), zoo=True)
    broker.cancel_stop("A", zoo=True)
    assert tuple(broker.stops()) == (("A", 10),)
    broker.cancel_stop("A")
    assert not tuple(broker.stops())


def test_a_refused_stop_leaves_the_shares_held_with_no_stop_resting_and_other_buys_keep_theirs() -> (  # noqa: E501
    None
):
    broker = Pretend(ARCHIVE, {}, stop_refused=("A",))
    broker.open(MON)
    refused, kept = broker.place(_order("r-1", A, 1)), broker.place(_order("r-2", B, 1, "15"))
    assert refused.reason is None and len(refused.fills) == 1, "the buy fills as usual"
    assert broker.holdings() == (("A", 1), ("B", 1)) and broker.stops() == (("B", 1),)
    assert "A" not in broker.resting_stops() and kept.reason is None
    assert (
        broker.place(_order("r-3", A, 1)).fills and broker.resting_stops()["A"][0] == 1
    ), "only the next buy's stop was refused"


def test_a_lagging_line_answers_working_at_once_and_fills_at_its_next_market_and_no_other_line_lags() -> None:  # fmt: skip # noqa: E501 - the card's fixed check name
    a, b = Line("A", "LSE", "GBP", 1), Line("B", "US", "USD", 1)
    mon, tue = date(2025, 11, 10), date(2025, 11, 11)
    days = {
        line: tuple(
            Bar(d, Decimal(50), Decimal(51), Decimal(49), Decimal(51), 1) for d in (mon, tue)
        )
        for line in (a, b)
    }
    broker = Pretend(days, {}, lagging={"A"})
    broker.open(mon)
    late = broker.place(Order("o-1", a, 10, Decimal(50), Decimal(1), Decimal(45)))
    prompt = broker.place(Order("o-2", b, 3, Decimal(50), Decimal(1), Decimal(45)))
    assert late.fills == () and "working" in str(late.reason)
    assert prompt.reason is None and len(prompt.fills) == 1
    assert broker.working() == ("o-1",) and broker.holdings() == (("B", 3),)
    broker.open(tue)
    report = broker.report("o-1")
    assert report is not None and [f.quantity for f in report.fills] == [10]
    assert report.fills[0].day == tue
