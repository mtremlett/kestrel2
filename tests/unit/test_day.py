"""day: decisions dated that day only, each rule's position read from the book, its sales
first, each buy sized from the book after the send before it, and no line bought again the
morning its stop or its rule sold it. Then the day's record: the book's gain after every cost
beside the market's, to the penny, or the lines on which the book is not the broker's."""

from __future__ import annotations

import shutil
from dataclasses import astuple, replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from functools import partial
from pathlib import Path

import pytest
from test_balanced import quiet
from test_orders import FIXED, at_fees

from desk import book, book_parts2, day, day_money, halt, simcity_fills, venues
from desk.broker import Crash, Fault, Fill, Pretend, Report, Restopping
from desk.halt import Blocker
from desk.lines import YARDSTICK, Line
from desk.orders import REAL_MONEY_LINES, Charges, Order, Refused, Sale, Settings, gate, pennies
from desk.store import Bar

#: the days' figures were worked by hand at IBKR's fixed London plan (3 pounds an order), so
#: they are judged at it, whatever the desk's schedule (test_orders.FIXED, DECISIONS 5 Dec)
pytestmark = pytest.mark.usefixtures("fixed_fees")


@pytest.fixture
def fixed_fees(monkeypatch: pytest.MonkeyPatch) -> None:
    at_fees(monkeypatch, FIXED)


DAYS = venues.sessions("LSE", date(2025, 1, 6), date(2025, 2, 28))[:23]
#: Bollinger buys the close of 9 under its lower band, and sells 10.5 over its middle
BOTH, FLAT = [9, 10.5, 10.5], [10] * 20


def _line(
    symbol: str, closes: list[int | float], reach: str = "0.5"
) -> tuple[Line, tuple[Bar, ...]]:
    half = Decimal(reach)
    return Line(symbol, "LSE", "GBP", 1), tuple(
        Bar(on, c, c + half, c - half, c, 10**7)
        for on, c in zip(DAYS, map(Decimal, map(str, closes)), strict=False)
    )


#: A to D and F alike; H falls to its stop of 8.1 at the last open; G's bars end too soon
ARCHIVE = dict(
    [*(_line(s, FLAT + BOTH) for s in "ABCD"), _line("H", [*FLAT, 9, 9, 8], "0.3")]
    + [_line("F", FLAT + BOTH), _line("G", [*FLAT[1:], 9])]
)
#: the same, with the yardstick too young for any rule: it closes at 10, 10, 10.2 and 10.1,
#: a pound under each open
MARKET = {
    **ARCHIVE,
    YARDSTICK: tuple(
        Bar(on, c + 1, c + 1, c, c, 10**7)
        for on, c in zip(DAYS[19:], map(Decimal, ("10", "10", "10.2", "10.1")), strict=True)
    ),
}

ARCHIVE_LINES = {line.symbol: line for line in ARCHIVE}
#: A to D, F move alike; the correlation and open-risk caps are test_book's (money-heat-cap)
ROOM = Settings(Decimal(10_000), open_risk=Decimal(1), lines=REAL_MONEY_LINES)
FIVE = replace(ROOM, new_lines=5, correlation=Decimal(2))


def _trade(
    root: Path, broker: Restopping, on: date, market: dict[str, Decimal] | None = None
) -> tuple[book.Sent, ...]:
    before = {line: tuple(b for b in bars if b.day < on) for line, bars in ARCHIVE.items()}
    rates = {"GBP": Decimal(1)}
    aged = dict.fromkeys(market or {}, (timedelta(0), timedelta(days=1)))  #: each as it is made
    shown = partial(day.trade, strangers=True, live=market, aged=aged)
    return shown(root, before, broker, FIVE, on, rates)


class Door:
    """Any broker, not the pretend one by name."""

    def __init__(self, inner: Pretend) -> None:
        self.report, self.place, self.fills = inner.report, inner.place, inner.fills
        self.holdings, self.stops, self.cancel = inner.holdings, inner.stops, inner.cancel
        self.restop, self.cancel_stop, self.sides = inner.restop, inner.cancel_stop, inner.sides


def test_a_buy_into_a_gap_down_open_is_refused_or_stopped_under_the_market(tmp_path: Path) -> None:
    """The signal's close is 9, its stop 8.1: an open at 8 is through the stop, so no buy is sent;
    an open at 8.5 rests the stop under 8.5; an open at the close changes nothing."""
    for live, root in ((Decimal(8), "through"), (Decimal("8.5"), "under"), (Decimal(9), "none")):
        broker = Pretend(ARCHIVE, {})
        broker.open(DAYS[21])
        first = _trade(tmp_path / root, Door(broker), DAYS[21], {"A": live})[0]
        stop = broker.resting_stops().get("A", (0, Decimal(0)))[1]
        assert (first.blocker, stop) == {
            "through": (Blocker.GATE, 0),
            "under": (None, Decimal("7.65")),
            "none": (None, Decimal("8.1")),
        }[root]


def test_the_day_sells_what_each_rule_holds_then_buys_from_the_book_after_each_send(
    tmp_path: Path,
) -> None:
    broker, sent = Pretend(ARCHIVE, {}), []
    for on in DAYS[21:]:
        broker.open(on)
        sent.append(_trade(tmp_path, Door(broker), on))
    bought, sold = sent
    assert [s.order_id[-1] for s in bought] == list("ABCDHF"), "G acted on a day not its last"
    assert all(s.reason is None for s in bought[:5]) and "5 holdings" in str(bought[5].reason)
    assert bought[5].blocker is Blocker.GATE and not any(s.blocker for s in bought[:5])
    assert [s.order_id[-1] for s in sold] == list("ABCDH"), "a decision left unanswered"
    assert all(s.reason is None and s.filled > 0 for s in sold[:4])
    again = (sold[4].filled, sold[4].blocker)  #: H is not bought again the morning its stop sold
    assert again == (0, Blocker.HELD) and "H was sold this morning" in str(sold[4].reason)
    assert book.positions(tmp_path) == {} == dict(broker.holdings())
    trips = book.round_trips(tmp_path, tuple(ARCHIVE))
    assert sorted(t.buy.symbol for t in trips) == list("ABCDH")

    def shut(order: Order | Sale) -> Report:
        raise Refused(f"{order.order_id}: not sent, the account was not checked today")

    door = Door(Pretend(ARCHIVE, {}))  #: a refusal at the broker's own door is the broker's
    door.place = shut
    assert {s.blocker for s in _trade(tmp_path / "shut", door, DAYS[21])[:5]} == {Blocker.BROKER}
    hand, first = Pretend(ARCHIVE, {}), next(iter(ARCHIVE))  #: A, bought by hand before the day
    hand.open(DAYS[21])
    order = Order("x-hand-A", first, 1, Decimal(10), Decimal(1), Decimal(9))
    book.send(tmp_path / "hand", hand, order, ROOM)
    held = _trade(tmp_path / "hand", hand, DAYS[21])[0]  #: a line held is not bought: said so
    assert held.blocker is Blocker.HELD and "A is held already" in str(held.reason)


def test_one_lines_fault_is_named_and_every_other_line_trades(tmp_path: Path) -> None:
    """A line whose currency has no rate today is named once on the morning's list; the rest
    of the round is made (4 Dec: one line failed every round and stopped all trading)."""
    odd = Line("Z", "LSE", "USD", 1)
    before = {line: tuple(b for b in bars if b.day < DAYS[21]) for line, bars in ARCHIVE.items()}
    before[odd] = before[next(iter(ARCHIVE))]
    broker = Pretend({**ARCHIVE, odd: before[odd]}, {})
    broker.open(DAYS[21])
    sent = day.trade(tmp_path, before, broker, FIVE, DAYS[21], {"GBP": Decimal(1)})
    listed = [b for b in halt.morning(tmp_path, DAYS[21])[Blocker.UNREAD] if b.order_id == "Z"]
    assert len(listed) == 1 and "no rate in pounds for USD" in listed[0].reason
    assert [s.order_id[-1] for s in sent][:2] == ["A", "B"] and sent[0].filled > 0


SHORT = {**MARKET, Line("Z", "LSE", "GBP", 1): MARKET[next(iter(ARCHIVE))]}  #: Z, as A


def _short_z(root: Path, days: int = 1, twice: bool = False) -> tuple[Pretend, day.Record]:
    """Z bought by the zoo and sold twice, the account short too (8 Dec, MSTR: a restart's second
    stop), or a sale booked twice (twice), the account flat; then the desk's days from the 22nd."""
    buy = f"{DAYS[21]:%Y%m%d}-zoo_x-Z"
    book.record_rates(root, DAYS[21], {"GBP": Decimal(1)})  #: as the round kept it
    book._record(root, [Fill("z1.01", buy, "Z", 1, Decimal(10), DAYS[21])])
    with (root / "ledger.csv").open("a", encoding="utf-8", newline="") as ledger:
        ledger.writelines(f"z{n}.01,{buy}-stop,Z,-1,9,{DAYS[21]}\n" for n in (2, 2 if twice else 3))
    broker = Pretend(SHORT, {})
    if not twice:
        broker.inject("Z", -1)
    for on in DAYS[21 : 21 + days]:
        broker.open(on)
        record = day.run(root, SHORT, broker, FIVE, on, {"GBP": Decimal(1)})
    return broker, record


def test_a_line_sold_beyond_its_buys_is_named_and_every_other_line_trades(tmp_path: Path) -> None:
    """A line sold short (its -1 failed every round of every line, 8 Dec) is alone named with its
    numbers and its sales' execution ids, nothing but its buy-back sent for it; the others trade."""
    broker, _ = _short_z(tmp_path)
    listed = [b for b in halt.morning(tmp_path, DAYS[21])[Blocker.UNREAD] if b.order_id == "Z"]
    assert len(listed) == 1 and "sells 2 but bought 1 of Z" in listed[0].reason
    assert "2 sales under 2 execution ids (z2.01, z3.01)" in listed[0].reason
    assert [o for o in broker.submitted() if "-Z" in o] == [f"{DAYS[21]:%Y%m%d}-buyback-Z"]
    assert book.positions(tmp_path)["A"] > 0, "one line's fault stopped the others"


def test_a_short_line_names_the_stop_that_sold_more_than_its_buy(tmp_path: Path) -> None:
    """The guilty order is named (8 Dec, MSTR: one stop sold 2 for a buy of 1); a ledger whose
    every sale matches its buy names no order."""
    book.record_rates(tmp_path, DAYS[21], {"GBP": Decimal(1)})
    buy = f"{DAYS[21]:%Y%m%d}-zoo_x-Z"
    book._record(tmp_path, [Fill("z1.01", buy, "Z", 2, Decimal(10), DAYS[21])])
    book._record(tmp_path, [Fill("z2.01", f"{buy}-stop", "Z", -1, Decimal(9), DAYS[21])])
    assert day.short(tmp_path) == {}, "a sale within its buy named"
    book._record(tmp_path, [Fill("z3.01", f"{buy}-stop", "Z", -2, Decimal(9), DAYS[21])])
    assert f"{buy}-stop sold 3 for a buy of 2" in day.short(tmp_path)["Z"]


def test_a_line_found_short_is_bought_back_once_through_the_risk_gate(tmp_path: Path) -> None:
    """A line the ledger and the account hold short is bought back to flat by the day's step, once,
    through the gate (no further), signal to fill, no stop or side left, its trip kept, replayed."""
    broker, record = _short_z(tmp_path, days=2)
    back, z = f"{DAYS[21]:%Y%m%d}-buyback-Z", next(x for x in SHORT if x.symbol == "Z")
    assert [o for o in broker.submitted() if "-Z" in o] == [back], "not bought back once"
    assert "Z" not in dict((*broker.holdings(), *broker.stops())), "the account not flat, unstopped"
    assert [book.own(tmp_path, {"Z": 0}, s) for s in book.Side] == [{}] * 3, "a side left apart"
    (link,) = [(c.strategy, c.filled) for c in book.chains(tmp_path) if c.order_id == back]
    assert (link, record.profit is None, "Z" in record.mismatches) == (("buyback", 1), False, False)
    trips = {t.buy.order_id: t.sell.order_id for t in book.round_trips(tmp_path, SHORT)}
    assert trips[back] == f"{DAYS[21]:%Y%m%d}-zoo_x-Z-stop", "the short's sale closed by no trip"
    ledger, rates = book.fills(tmp_path), {"GBP": Decimal(1)}
    found = {m.fill for m in simcity_fills.replay(lambda *_: (), SHORT, ledger, {}, FIVE, rates)}
    assert not found & {f.execution_id for f in ledger if f.order_id == back}, "not as replayed"
    for name, n in ((back, 2), (back.replace("buyback", "zoo_x"), 1)):  #: past flat; not its own
        with pytest.raises(Refused, match="bought back to flat by its buy-back alone"):
            gate(Order(name, z, n, Decimal(10), Decimal(1), Decimal(9)), FIVE, {"Z": -1})


def test_a_held_line_with_no_rate_refuses_only_the_buys_its_market_cannot_count(
    tmp_path: Path,
) -> None:
    """A dollar line held on a day the dollar has no rate in pounds (SimCity's no-rate night, 5 Dec:
    the whole day died at its first buy): no default rate counts it, so a buy in its market is
    refused with the reason, and every other buy is sent."""
    held = Line("Z", "US", "USD", 1, underlying="M")
    shared = replace(next(iter(ARCHIVE)), underlying="M")  #: A, on Z's market
    before = {line: tuple(b for b in bars if b.day < DAYS[21]) for line, bars in ARCHIVE.items()}
    before = {shared if line.symbol == "A" else line: bars for line, bars in before.items()}
    before[held] = tuple(replace(b, day=on) for b, on in zip(before[shared], DAYS, strict=False))
    book._record(tmp_path, [Fill("z.1", f"{DAYS[0]}-bollinger-Z", "Z", 5, Decimal(10), DAYS[0])])
    buy = Order(f"{DAYS[0]}-bollinger-Z", held, 5, Decimal(10), Decimal("0.79"), Decimal(9))
    book_parts2.rest(tmp_path, buy)  #: as its send kept it: its open risk counted at its own rate
    broker = Pretend({**ARCHIVE, held: before[held]}, {})
    broker.inject("Z", 5)
    broker.open(DAYS[21])
    quiet(tmp_path, DAYS[21])
    sent = {
        s.order_id[-1]: s
        for s in day.trade(tmp_path, before, broker, FIVE, DAYS[21], {"GBP": Decimal(1)})
    }
    assert sent["A"].filled == 0 and "no rate in pounds for USD" in str(sent["A"].reason)
    assert sent["B"].filled > 0


@pytest.mark.parametrize("bad", [Decimal(0), Decimal(-1), Decimal(10), Decimal("0.01")])
def test_one_lines_bad_price_is_named_and_every_other_line_trades(
    tmp_path: Path, bad: Decimal
) -> None:
    """A line whose live price is 0, below 0 or ten times its close is named once on the morning's
    list and refused; the other lines trade (4 Dec, R-MONEY-89: today it kills the day)."""
    before = {line: tuple(b for b in bars if b.day < DAYS[21]) for line, bars in ARCHIVE.items()}
    broker = Pretend(ARCHIVE, {})
    broker.open(DAYS[21])
    odd = list(before)[1]
    live = {odd.symbol: bad * before[odd][-1].close if bad >= 10 or bad == Decimal("0.01") else bad}
    sent = day.trade(tmp_path, before, broker, FIVE, DAYS[21], {"GBP": Decimal(1)}, live=live)
    listed = [
        b for b in halt.morning(tmp_path, DAYS[21])[Blocker.UNREAD] if b.order_id == odd.symbol
    ]
    assert len(listed) == 1 and "price" in listed[0].reason
    assert [s for s in sent if s.order_id[-1] == "A"][0].filled > 0
    assert not [s for s in sent if s.order_id[-1] == odd.symbol[-1]], "nothing sent for it"


def test_a_buy_is_cut_to_one_percent_of_the_lines_twenty_day_traded_value(tmp_path: Path) -> None:
    """SIZ-10: the day feeds each line's own bars to the size, so a thin line buys fewer shares
    than the same line trading 10**7 a day, and never over 1% of the pounds it traded."""
    on, bought = DAYS[21], {}
    for name, volume in (("deep", 10**7), ("thin", 100)):
        bars = {k: tuple(replace(b, volume=volume) for b in v) for k, v in ARCHIVE.items()}
        before = {k: tuple(b for b in v if b.day < on) for k, v in bars.items()}
        broker = Pretend(bars, {})
        broker.open(on)
        root = tmp_path / name
        day.trade(root, before, broker, FIVE, on, {"GBP": Decimal(1)}, strangers=True)
        bought[name] = book.positions(root)["A"]
    traded = sum(b.close * 100 for b in ARCHIVE[ARCHIVE_LINES["A"]][1:21])
    assert 0 < bought["thin"] < bought["deep"]
    assert bought["thin"] * 9 <= traded / 100


def test_a_buy_whose_expected_gain_is_under_twice_its_round_trip_cost_is_flagged(
    tmp_path: Path,
) -> None:
    """TRD-10: the flat fixture moves a penny or so a day, under twice its round trip: the buy is
    told as THIN and still sent (a flag, never a skip)."""
    on, told = DAYS[21], list[str]()
    before = {k: tuple(b for b in v if b.day < on) for k, v in ARCHIVE.items()}
    broker = Pretend(ARCHIVE, {})
    broker.open(on)
    rates = {"GBP": Decimal(1)}
    sent = day.trade(tmp_path, before, broker, FIVE, on, rates, lambda *said: told.append(said[1]))
    assert [t for t in told if "THIN" in str(t)], told
    assert book.positions(tmp_path).get("A") and sent[0].reason is None


def test_a_day_the_book_is_not_the_brokers_buys_nothing_and_sells_only_lines_that_agree(
    tmp_path: Path,
) -> None:
    broker = Pretend(ARCHIVE, {})
    broker.open(DAYS[21])
    broker.inject("Z", 5)  #: bought by hand: a line the day has no order for
    stale = {line: bars[:20] for line, bars in ARCHIVE.items()}  #: no bar yet for the day before
    room, pounds = ROOM, {"GBP": Decimal(1)}
    assert day.trade(tmp_path, stale, broker, room, DAYS[21], pounds) == (), "decided on old bars"
    unread = halt.morning(tmp_path, DAYS[21])[Blocker.UNREAD]  #: no silence: every line is named
    assert [b.order_id for b in unread] == list("ABCDHFG")
    bought = _trade(tmp_path, broker, DAYS[21])  #: Z differs: only Z's orders refused
    assert [s.order_id[-1] for s in bought] == list("ABCDHF") and "Z" not in broker.submitted()
    assert [s.filled > 0 for s in bought] == [True] * 5 + [False], "one line stopped the others"
    assert len(halt.morning(tmp_path, DAYS[21])[Blocker.BOOK]) == 1, "Z is said on the list"
    #: the morning's list as its last run left it: G unread, F at the gate, no order at the book
    assert [len(b) for b in halt.morning(tmp_path, DAYS[21]).values()] == [1, 0, 0, 1, 0, 1, 0, 0]
    broker.inject("Z", -5)
    broker.open(DAYS[22])
    broker.inject("A", -1)  #: one share of A sold by hand
    sold = _trade(tmp_path, broker, DAYS[22])
    assert [s.order_id[-1] for s in sold] == list("ABCDH"), "a decision left unanswered"
    assert [s.filled > 0 for s in sold[:4]] == [False, True, True, True], "A sold, or B to D kept"
    assert [s.blocker for s in sold] == [Blocker.BOOK, None, None, None, Blocker.HELD]
    assert "['A']" in str(sold[0].reason) and list(book.positions(tmp_path)) == ["A"]
    listed = halt.morning(tmp_path, DAYS[22])  #: a sale refused is on the list like a buy
    assert [b.order_id[-1] for b in listed[Blocker.BOOK] + listed[Blocker.HELD]] == ["A", "H"]
    dying = Pretend(ARCHIVE, {"A": Fault.CRASH})
    dying.open(DAYS[21])
    with pytest.raises(Crash):  #: only a refusal is an answer: the desk dying is not
        _trade(tmp_path / "dying", dying, DAYS[21])
    opened = halt.morning(tmp_path / "dying", DAYS[21])  #: its list opened before any order went
    assert [b.order_id for b in opened[Blocker.UNREAD]] == ["G"]
    dying.open(DAYS[22])  #: the fill it died on is the broker's alone: the first record its day's
    with pytest.raises(ValueError, match="no record yet for .*2025, 2, 4"):
        day.publish(tmp_path / "dying", MARKET, dying, ROOM, DAYS[22])
    part = Pretend(ARCHIVE, {"A": Fault.PARTIAL, "C": Fault.CRASH})
    part.open(DAYS[21])
    with pytest.raises(Crash):
        _trade(tmp_path / "part", part, DAYS[21])
    #: A's part fill is listed as answered and stays, the desk started again; so wait the unreached
    for again in (False, True):
        kept = halt.morning(tmp_path / "part", DAYS[21])[Blocker.BROKER]
        got = [(b.order_id[-1], b.filled) for b in kept if b.filled]
        assert (got, len(kept)) == ([("A", 110)], 1 if again else 5), f"dropped: {again}"
        _trade(tmp_path / "part", part, DAYS[21])


def test_a_day_with_the_kill_switch_on_sends_nothing_and_every_order_is_answered_so(
    tmp_path: Path,
) -> None:
    broker = Pretend(ARCHIVE, {})
    broker.open(DAYS[21])
    _trade(tmp_path, broker, DAYS[21])
    book.turn(tmp_path, book.Switch.ON, datetime(2025, 2, 5, 7, tzinfo=UTC), "his word")
    broker.open(DAYS[22])  #: H's stop sells at the broker, switch or no switch
    answers = _trade(tmp_path, Door(broker), DAYS[22])
    assert [s.order_id[-1] for s in answers] == list("ABCDH"), "a decision left unanswered"
    assert all(s.filled == 0 and "kill switch" in str(s.reason) for s in answers[:4])
    assert [s.blocker for s in answers] == [*[Blocker.KILL] * 4, Blocker.HELD]
    assert halt.stopped(tmp_path, DAYS[22]) == 4, "what the switch refused, not counted"
    assert len(broker.submitted()) == 5 and list(book.positions(tmp_path)) == list("ABCD")


def _run(root: Path, broker: Pretend, on: date) -> day.Record:
    """The day whole, handed every bar there is: it must use none after the day's own."""
    broker.open(on)
    return day.run(root, MARKET, broker, FIVE, on, {"GBP": Decimal(1)})


def test_the_days_kept_interest_is_worked_at_the_kept_bank_rate_and_none_kept_keeps_none(
    tmp_path: Path,
) -> None:
    """RB-774: the record keeps interest at the kept Bank Rate, as he is told; none kept, none."""

    def lived(root: Path) -> day.Record:
        broker = Pretend(MARKET, {})
        return [_run(root, broker, on) for on in (DAYS[21], DAYS[22])][-1]

    rated, bare = tmp_path / "rated", tmp_path / "bare"
    rated.mkdir()
    bare.mkdir()
    (rated / "bank-rate.txt").write_text(f"{date(2025, 1, 2)} 2.00\n", encoding="utf-8")
    last = lived(rated)
    owed = book.interest(rated, tuple(MARKET), FIVE.capital, Decimal("0.02"), DAYS[21], DAYS[22])
    assert last.interest == pennies(owed) > 0, "the kept interest is not at the kept Bank Rate"
    none = lived(bare)
    assert none.interest is None, "an interest figure kept with no Bank Rate kept"
    assert last.profit == none.profit, "the interest leaked into the profit"


def test_interest_is_its_own_column_beside_profit_at_risk_free(tmp_path: Path) -> None:
    (tmp_path / "bank-rate.txt").write_text(f"{date(2025, 1, 2)} 4.00\n", encoding="utf-8")
    broker = Pretend(MARKET, {})
    last = [_run(tmp_path, broker, on) for on in (DAYS[21], DAYS[22])][-1]
    assert (last.interest, last.profit) == (Decimal("1.06"), Decimal("-253.95"))


def test_the_days_record_is_the_books_gain_after_every_cost_beside_the_markets(
    tmp_path: Path,
) -> None:
    broker, capital = Pretend(MARKET, {}), ROOM
    pounds = [tuple(map(Decimal, row.split())) for row in ("15 7.89 7.89 0 0", "15 7.74 10.21 0 0")]
    #: 221 each of A to D bought at 10.5 and of H at 9, where each closes: the costs alone,
    #: and five fills' shares worth 11,271.00 for the next day to open from
    first = (DAYS[21], Decimal("-30.78"), pounds[0], Decimal("200.00"), (), Decimal("11271.0"), 5)
    #: no halt, so it counts; and the heat: 221 each to a stop under its fill: A to D 1.05, H 0.9
    assert astuple(_run(tmp_path, broker, DAYS[21])) == (
        *first,
        (),
        0,
        Decimal("1127.10"),
        Decimal("0.00"),
        None,  #: no Bank Rate kept, so no interest is kept
        Decimal("-30.78"),
        Decimal("0.00"),
        Decimal("0.00"),
        Decimal("11271.00"),
        Decimal("0.00"),
        Decimal("0.00"),
        True,
    )  #: the currency and the interest, beside the profit; the desk's own is all of it, the rest 0
    with pytest.raises(ValueError, match="the day is over"):  #: the ledger has later fills
        day.run(tmp_path, MARKET, broker, capital, DAYS[19], {"GBP": Decimal(1)})
    assert len(broker.submitted()) == 5, "orders sent on old decisions, for a day that is over"
    #: A to D sold where they closed, and H by its stop at 8: 221 lost, and 32.945 of costs
    last = (DAYS[22], Decimal("-253.95"), pounds[1], Decimal("-98.04"), (), Decimal(0), 10)
    assert astuple(_run(tmp_path, broker, DAYS[22])) == (
        *last,
        (),
        0,
        0,
        Decimal("0.00"),
        None,
        Decimal("-253.95"),
        Decimal("0.00"),
        Decimal("0.00"),
        Decimal("0.00"),
        Decimal("0.00"),
        Decimal("0.00"),
        True,
    )
    with pytest.raises(ValueError, match="VUAG"):  #: a desk given no yardstick has no record
        bare = Pretend(ARCHIVE, {})
        bare.open(DAYS[21])
        day.run(tmp_path / "bare", ARCHIVE, bare, capital, DAYS[21], {"GBP": Decimal(1)})
    for profit, differ in ((Decimal(1), ("A",)), (None, ())):
        with pytest.raises(ValueError, match="2025-02-05"):  #: a number, or the lines: never both
            day.Record(
                DAYS[22], profit, Charges(*pounds[0]), Decimal(0), differ, Decimal(0), 0, (), 0
            )
    unsaid = day.Record(DAYS[22], Decimal(1), Charges(*pounds[0]), Decimal(0), (), Decimal(0), 0)
    assert (unsaid.halted, unsaid.stopped, unsaid.counts) == ((), None, False), "counted"


def test_a_day_with_a_halt_in_force_buys_nothing_says_so_in_its_record_and_does_not_count(
    tmp_path: Path,
) -> None:
    broker, capital = Pretend(MARKET, {}), ROOM
    early = datetime(2025, 2, 3, 18, tzinfo=UTC)
    halt.call(tmp_path, early, "the market fell 5%")
    quiet = _run(tmp_path, broker, DAYS[21])
    assert broker.submitted() == (), "bought while a halt was in force"
    said = (quiet.profit, quiet.halted, quiet.stopped, quiet.counts)
    assert said == (Decimal("0.00"), (early,), 6, False)
    blocked = halt.morning(tmp_path, DAYS[21])  #: every buy the rules asked for, and why not
    assert [b.order_id[-1] for b in blocked[Blocker.HALT]] == list("ABCDHF")
    assert all("a halt is in force, called 2025-02-03" in b.reason for b in blocked[Blocker.HALT])
    #: and G, whose bars end too soon for any rule to decide: nothing else
    unread = blocked[Blocker.UNREAD]
    assert [b.order_id for b in unread] == ["G"] and "G: no bar" in unread[0].reason
    assert sum(map(len, blocked.values())) == 7
    assert day.records(tmp_path) == (quiet,), "the halt not kept as it was published"
    assert "halted,stopped" in (tmp_path / day.RECORDS).read_text("utf-8").splitlines()[0]
    #: a halt lifted after the morning it stopped, the lift dated the evening before: the day
    #: still does not count, for its own list says what the send path did
    dated, door = tmp_path / "dated", Pretend(MARKET, {})
    wrong = halt.call(dated, early, "his word")
    door.open(DAYS[21])
    assert {s.blocker for s in _trade(dated, door, DAYS[21])} == {Blocker.HALT}
    halt.lift(dated, wrong, early, "dated the evening before")
    misdated = day.publish(dated, MARKET, door, capital, DAYS[21])
    assert (misdated.halted, misdated.stopped, misdated.counts) == ((), 6, False)
    other, selling = tmp_path / "other", Pretend(MARKET, {})
    bought = _run(other, selling, DAYS[21])
    assert (bought.halted, bought.stopped, bought.counts) == ((), 0, True)
    assert [b.order_id[-1] for b in halt.morning(other, DAYS[21])[Blocker.GATE]] == ["F"]
    late = datetime(2025, 2, 5, 6, tzinfo=UTC)
    halt.call(other, late, "his word")
    sold = _run(other, selling, DAYS[22])  #: the rules and the stops sell as ever: the same number
    assert (sold.profit, sold.halted, sold.counts) == (Decimal("-253.95"), (late,), False)
    assert book.positions(other) == {} and day.records(other) == (bought, sold)


def test_a_halt_lifted_before_any_market_opened_costs_no_day_and_one_in_force_in_london_hours_does(
    tmp_path: Path,
) -> None:
    early = datetime(2025, 2, 3, 18, tzinfo=UTC)
    for folder, lifted_at, halted, counts in (
        ("before", datetime(2025, 2, 5, 7, 15, tzinfo=UTC), (), True),
        ("open", datetime(2025, 2, 5, 8, 1, tzinfo=UTC), (early,), False),
    ):
        root, broker = tmp_path / folder, Pretend(MARKET, {})
        called = halt.call(root, early, "the night's run was red")
        quiet = _run(root, broker, DAYS[21])
        assert (quiet.halted, quiet.counts) == ((early,), False), "in force all day: it is lost"
        unknown = date(2030, 1, 2)  #: hours the calendar does not hold: named as before
        assert halt.costing(root, unknown, MARKET) == halt.on(root, unknown) != ()
        halt.lift(root, called, lifted_at, "its cause is gone")
        after = _run(root, broker, DAYS[22])
        assert (after.halted, after.stopped, after.counts) == (halted, 0, counts), (
            f"lifted {lifted_at:%H:%M} UTC on a day London opened at 08:00: a halt costs a day "
            "only if it was in force while a market the desk trades was open"
        )
        assert halt.said(root, DAYS[22]) is not None, "the lift is still said that day"


def test_a_day_whose_book_is_not_the_brokers_names_the_lines_and_withholds_its_profit(
    tmp_path: Path,
) -> None:
    after, capital = date(2025, 2, 6), ROOM  #: a day more, no price moving
    longer = {line: (*bars, replace(bars[-1], day=after)) for line, bars in MARKET.items()}
    broker = Pretend(longer, {})
    assert _run(tmp_path, broker, DAYS[21]).mismatches == ()
    broker.inject("Z", 5)  #: bought by hand, after the day's record
    record = _run(tmp_path, broker, DAYS[22])
    withheld = (record.profit, record.mismatches, record.counts)
    assert withheld == (None, ("Z",), False), "a mismatched day given a number, or counted"
    sold = (record.costs.commission, record.market)
    assert sold == (Decimal(15), Decimal("-98.04")), "A to D still sold, their costs still shown"
    broker.inject("Z", -5)  #: put right the day after: the day stays without a plain number
    for on in DAYS[20:]:  #: no record is made again, and none before one already published
        with pytest.raises(ValueError, match="never rewritten"):
            day.publish(tmp_path, MARKET, broker, capital, on)
    assert day.records(tmp_path)[-1] == record, "the day not kept as it was published"
    #: nothing sent the day after, the books agreeing again: the two days' number, published whole
    book.record_rates(tmp_path, after, {"GBP": Decimal(1)})
    whole = astuple(day.publish(tmp_path, longer, broker, capital, after))
    costs = tuple(map(Decimal, "15 7.74 10.21 0 0".split()))
    assert whole[1:8] == (Decimal("-253.95"), costs, Decimal("-98.04"), (), Decimal(0), 10, ())
    #: a desk whose first day is withheld: its next number runs from before that first day
    other, late = tmp_path / "other", Pretend(MARKET, {})
    late.inject("Z", 5)
    assert _run(other, late, DAYS[21]).profit is None
    sent = late.submitted()
    late.inject("Z", -5)  #: the yardstick closed at 10 before the first day, and at 10.1 now
    with pytest.raises(ValueError, match="the day is over"):  #: its record made, no fill since
        day.run(other, MARKET, late, capital, DAYS[21], {"GBP": Decimal(1)})
    assert late.submitted() == sent, "orders sent on old decisions, for a day whose record is made"
    assert _run(other, late, DAYS[22]).market == Decimal("100.00")
    with pytest.raises(ValueError, match="the day is over"):  #: nor the newest of two records
        day.run(other, MARKET, late, capital, DAYS[22], {"GBP": Decimal(1)})
    (tmp_path / day.RECORDS).write_text("2025-02-05,1,0,0,0,0,0,0,0,0", encoding="utf-8")
    with pytest.raises(ValueError, match="not the desk's records"):  #: its first line not the names
        day.records(tmp_path)
    #: a row kept without its halts and its stopped signals is a record made without them
    bare = day.Record(DAYS[22], Decimal(1), Charges(*costs), Decimal(0), (), Decimal(0), 0)
    book._write(tmp_path / day.RECORDS, [day.HEADER, day._row(bare)[:10]])
    assert day.records(tmp_path) == (bare,) and not bare.counts, "a day nobody sent for counted"


def test_a_session_the_desk_missed_is_named_and_gets_its_record_before_any_later_day(
    tmp_path: Path,
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    broker, capital = Pretend(MARKET, {}), ROOM
    broker.open(DAYS[21])
    _trade(tmp_path, broker, DAYS[21])  #: the desk dies before the day's record
    with pytest.raises(ValueError, match="the day is over"):  #: with no record yet, all the same
        _trade(tmp_path, broker, DAYS[19])
    broker.open(DAYS[22])  #: and is off: H's stop sells at the broker all the same
    with pytest.raises(ValueError, match="the day is over"):  #: that sale not yet collected
        _trade(tmp_path, broker, DAYS[21])
    assert len(broker.submitted()) == 5, "orders sent on old decisions, for a day that is over"
    with pytest.raises(ValueError, match="no record yet for .*2025, 2, 4"):  #: the first is its
        day.publish(tmp_path, MARKET, broker, capital, DAYS[22])
    bought = day.publish(tmp_path, MARKET, broker, capital, DAYS[21])
    #: the record made late is the day's own: the stop's sale, in the ledger by now, is not its
    assert (bought.profit, bought.worth, bought.counted) == (
        Decimal("-30.78"),
        Decimal("11271.0"),
        5,
    )
    with pytest.raises(ValueError, match=r"2025-02-06: no record yet for .*2025, 2, 5"):
        day.publish(tmp_path, MARKET, broker, capital, date(2025, 2, 6))
    book.record_rates(tmp_path, DAYS[22], {"GBP": Decimal(1)})
    first = next(iter(MARKET))  #: A, still held: its bar for the day is owed, not yesterday's
    held = book.positions(tmp_path)
    owing = {line: bars[:-1] if line.symbol in held else bars for line, bars in MARKET.items()}
    one = tmp_path_factory.mktemp("refused")
    shutil.copytree(tmp_path, one, dirs_exist_ok=True)
    every = day.publish(one, owing, broker, capital, DAYS[22])  #: all owed: named, published
    assert every.profit is None and every.worth == 0
    assert every.mismatches == tuple(sorted(s + day_money.NO_CLOSE_OWED for s in held))
    assert all(day_money.is_owed(m) for m in every.mismatches)
    with pytest.raises(day_money.CloseOwed):
        day_money.close(owing, first, DAYS[22])
    #: the held lines but A have theirs: A is named, the rest valued, the profit withheld
    shutil.rmtree(one)
    shutil.copytree(tmp_path, one)
    refused = day.publish(one, {**MARKET, first: MARKET[first][:-1]}, broker, capital, DAYS[22])
    assert (refused.profit, refused.mismatches) == (None, ("A" + day_money.NO_CLOSE_OWED,))
    assert refused.worth > 0, "the other lines were not valued"
    assert day.records(one)[-1] == refused, "the named line reads back from the comma file"
    halted = replace(first, suspended=frozenset({DAYS[22]}))  #: unless it did not trade
    rest = {line: bars for line, bars in MARKET.items() if line != first}
    missed = day.publish(tmp_path, {**rest, halted: MARKET[first][:-1]}, broker, capital, DAYS[22])
    #: H's 110.50 lost and its stop's 3.00, 0.5625 and 1.6875 of costs, in the missed day's record
    assert (missed.profit, missed.costs.total) == (Decimal("-228.95"), Decimal("7.95"))
    assert day.records(tmp_path) == (bought, missed), "a record lost, or not kept in order"
    never = (bought.stopped, missed.stopped, missed.counts)  #: its orders were never sent
    assert never == (0, None, False), "a day the desk sent no orders on, counted"


def test_a_record_opens_from_what_the_last_one_closed_on_at_each_days_own_rate(
    tmp_path: Path,
) -> None:
    dollar, capital, (fri, mon) = Line("U", "US", "USD", 1), ROOM, DAYS[19:21]
    #: three days' closes, each a dollar over its open
    closes = zip(DAYS[18:21], map(Decimal, (50, 51, 52)), strict=True)
    held = tuple(Bar(on, c - 1, c + 1, c - 2, c, 10**7) for on, c in closes)
    archive = {dollar: held, YARDSTICK: tuple(replace(bar, close=Decimal(10)) for bar in held)}
    broker, at = Pretend(archive, {}), {"USD": Decimal("0.8005"), "GBP": Decimal(1)}
    broker.open(fri)  #: ten bought by hand at the open of 50, through the send path
    book.send(
        tmp_path, broker, Order("1-r-A", dollar, 10, Decimal(50), at["USD"], Decimal(45)), capital
    )
    first = day.run(tmp_path, archive, broker, capital, fri, at)
    #: 400.25 pounds paid for what closes at 510 dollars, 408.255 pounds: 8.005 gained, 1.60
    #: of costs; the worth is kept exact, so the days after add up to the penny
    costs = Charges(*map(Decimal, ("0.8", "0.34", "0.34", "0.12", "0")))
    assert astuple(first)[1:7] == (
        Decimal("6.40"),
        astuple(costs),
        Decimal(0),
        (),
        Decimal("408.255"),
        1,
    )
    #: five more bought after Friday's record, and a rate kept on the Saturday: neither is lost
    book.send(
        tmp_path, broker, Order("2-r-B", dollar, 5, Decimal(50), at["USD"], Decimal(45)), capital
    )
    book.record_rates(tmp_path, date(2025, 2, 1), {"USD": Decimal("0.7")})
    broker.open(mon)
    #: Monday's own rate is missing (never Saturday's carried): U is named, the profit withheld,
    #: and the day goes on (5 Dec, pattern 20: a missing rate stopped the whole day)
    unrated = tmp_path.with_name(tmp_path.name + "-unrated")
    shutil.copytree(tmp_path, unrated)
    named = day.publish(unrated, archive, broker, capital, mon)
    assert (named.profit, named.mismatches, named.heat) == (
        None,
        ("U" + day_money.NO_RATE_OWED,),
        None,
    )
    assert day_money.is_owed(named.mismatches[0])
    second = day.run(tmp_path, archive, broker, capital, mon, {**at, "USD": Decimal("0.75")})
    #: 780 dollars at 0.75 are 585 pounds: Friday's 408.255 are 390, 18.255 fewer; the five
    #: that cost 200.125 pounds on Friday are 195, 5.125 fewer, and their 1.20 of costs are in
    #: this record, the first to count them
    assert (second.profit, second.costs.total) == (Decimal("-24.58"), Decimal("1.20"))
    assert (second.worth, second.counted) == (Decimal(585), 2)
    assert not any(halt.morning(tmp_path, mon).values()), "a morning that blocked nothing"
    shut = date(2025, 2, 17)  #: New York is shut, so U is owed no bar: the yardstick alone is
    assert day.trade(tmp_path, archive, broker, capital, shut, at) == ()
    assert [b.order_id for b in halt.morning(tmp_path, shut)[Blocker.UNREAD]] == [YARDSTICK.symbol]


def test_a_backtest_day_sells_a_third_at_1r_as_the_round_does(tmp_path: Path) -> None:
    """money-thirds-backtest (canon B2): a desk holding of 9 bought at Thursday's open of 40, its
    stop at 36 (R 4), is never judged on Wednesday's close of 45, before it was held; it closes at
    44 on Friday (+1R, so STP-03 locks its stop at 43): Monday's backtest day sells a third at
    Monday's open of 44, never Friday's close, the sale dated the session it was decided on as
    the rounds date it; the rest's stop, raised to the buy price, is never lowered under the
    lock, and Monday's low of 43.5 leaves it unhit. A line with no bar of the session
    before (S, no Friday) is left out of Monday's thirds, as the round leaves it out
    (bar_rounds._fit); the third Friday decided for it, which no market could fill, is on
    Friday's list."""
    line, stale, (thu, fri, mon) = (
        Line("U", "LSE", "GBP", 1),
        Line("S", "LSE", "GBP", 1),
        DAYS[18:21],
    )
    rows = ((40, 39, 45), (40, 39, 40), (40, 39, 44), (44, 43.5, 44))  #: open, low, close
    bars = tuple(
        Bar(on, Decimal(o), Decimal(46), Decimal(low), Decimal(c), 10**7)
        for on, (o, low, c) in zip(DAYS[17:21], rows, strict=True)
    )
    held = (bars[0], replace(bars[1], close=Decimal(45)), bars[3])  #: +1R on Thursday's close
    archive, capital = {line: bars, stale: held, YARDSTICK: bars}, ROOM
    broker, at = Pretend(archive, {}), {"GBP": Decimal(1)}
    broker.open(thu)
    for x in (line, stale):
        book.send(
            tmp_path, broker, Order(f"1-r-{x.symbol}", x, 9, *map(Decimal, (40, 1, 36))), capital
        )
    day.run(tmp_path, archive, broker, capital, thu, at)
    for on in (fri, mon):
        broker.open(on)
        day.run(tmp_path, archive, broker, capital, on, at)
    sold = [
        (f.order_id, f.quantity, f.price, f.day) for f in book.fills(tmp_path) if f.quantity < 0
    ]
    assert sold == [
        (f"1-r-U-tp1-d{fri:%Y%m%d}", -3, Decimal(44), mon),
    ]
    assert book.levels(tmp_path)["1-r-U-stop"] == 43, "the lock was lowered"
    (refused,) = halt.morning(tmp_path, fri)[Blocker.BROKER]
    assert refused.order_id == f"1-r-S-tp1-d{thu:%Y%m%d}", "a third no market filled, unnamed"


def test_a_holding_whose_stop_was_lost_is_on_that_days_list_with_the_stop_to_put_back(
    tmp_path: Path,
) -> None:
    broker, room = Pretend(ARCHIVE, {}), ROOM
    broker.open(DAYS[21])
    _trade(tmp_path, broker, DAYS[21])
    lost, more, half = (broker._stops[symbol] for symbol in "ACD")
    broker._faults["D"] = Fault.PARTIAL  #: half of D sold: what is left is the buy's
    book.send(tmp_path, broker, Sale("s-1", ARCHIVE_LINES["D"], half.shares), room)
    for symbol in "ABD":  #: by hand; and B's shares are not the book's, C's stop is for more
        broker.cancel_stop(symbol)
    broker.inject("B", 1)
    broker._stops["C"] = replace(more, shares=more.shares + 5)
    record = day.publish(tmp_path, MARKET, broker, room, DAYS[21])
    held, kept = book.positions(tmp_path), book.levels(tmp_path)
    assert kept[lost.order_id] == lost.level and record.mismatches == tuple("ABCD")
    assert held["D"] == half.shares - half.shares // 2, "D not half sold"
    put = "shares held, 0 under a stop at the broker; put back"
    assert [(b.order_id, b.reason) for b in halt.morning(tmp_path, DAYS[21])[Blocker.BOOK]] == [
        (stop.order_id, f"{s}: {held[s]} {put} {stop.order_id}, selling {held[s]} at {stop.level}")
        for s, stop in (("A", lost), ("D", half))
    ], "not told that day, told of shares the broker may not hold, or under another stop"
    broker.open(DAYS[22])  #: a session missed, A still bare: no list for a day nobody sent for
    book.record_rates(tmp_path, DAYS[22], {"GBP": Decimal(1)})
    day.publish(tmp_path, MARKET, broker, room, DAYS[22])
    assert halt.stopped(tmp_path, DAYS[22]) is None, "a list for a day whose orders never went"


def test_records_kept_before_currency_and_interest_are_read_not_refused(tmp_path: Path) -> None:
    """The live desk's records.csv of 16 November, written before the FX columns: Charges' own
    'currency' column stays in its place and the record reads (London NO-GO, 23 Nov 05:30)."""
    names = "day,profit,commission,spread,slippage,currency,uk_taxes,market,worth,counted,heat"
    first = "2026-11-16,-35.95,3.76,1.85,1.85,0.55,0.00,-36.26,3675.63,2,163.15,,0"
    (tmp_path / day.RECORDS).write_text(f"{names},halted,stopped,differ\n{first}\n", "utf-8")
    (kept,) = day.records(tmp_path)
    assert (kept.day, kept.profit) == (date(2026, 11, 16), Decimal("-35.95"))
    assert kept.costs.currency == Decimal("0.55"), "Charges' currency moved or lost"


def test_one_home_gives_each_buy_refusal_or_none(tmp_path: Path) -> None:
    """R-RUNNER-445: an ISA-no line, a hand-parked line and a held line each get their refusal."""
    line = Line("A", "LSE", "GBP", 1)
    (tmp_path / "parked.csv").write_text("symbol,who,why\nB,him,a test\n", encoding="utf-8")
    rising = tuple(Bar(DAYS[0], (c := Decimal(100 + i)), c, c, c, 1) for i in range(200))
    ask = partial(day.refusal, bars=rising, by_symbol={"ISF": rising})  #: above both averages
    assert (no_isa := ask(tmp_path, "n", replace(line, isa=False), {})) and "ISA" in no_isa[0]
    assert (hand := ask(tmp_path, "n", replace(line, symbol="B"), {}))
    assert hand[1] is Blocker.GATE and "parked by hand" in hand[0]
    assert (held := ask(tmp_path, "n", line, {"A": 5})) and held[1] is Blocker.HELD
    assert ask(tmp_path, "n", line, {}) is None


def test_the_days_record_leaves_out_the_shares_conformances_own_book_holds(tmp_path: Path) -> None:
    broker = Pretend(MARKET, {})
    book._record(tmp_path / "conformance", [Fill("c.1", "c-1", "Z", 5, Decimal(1), DAYS[20])])
    broker.inject("Z", 5)  #: conformance's own, held at the broker beside the desk's
    assert _run(tmp_path / "desk", broker, DAYS[21]).mismatches == ()
    stray = Pretend(MARKET, {})  #: a holding nobody's book owns is still named
    stray.inject("Y", 2)
    stray.inject("Z", 5)
    assert day.publish(tmp_path / "d2", MARKET, stray, ROOM, DAYS[21]).mismatches == ("Y",)


@pytest.mark.parametrize("close", [Decimal(0), Decimal(-1)])
def test_one_lines_bad_close_is_named_and_every_other_line_trades(
    tmp_path: Path, close: Decimal
) -> None:
    """A line whose last close is 0 or below is refused like a bad live price (R-MONEY-89)."""
    before = {line: tuple(b for b in bars if b.day < DAYS[21]) for line, bars in ARCHIVE.items()}
    odd = list(before)[1]
    before[odd] = (*before[odd][:-1], replace(before[odd][-1], close=close))
    broker = Pretend(ARCHIVE, {})
    broker.open(DAYS[21])
    sent = day.trade(tmp_path, before, broker, FIVE, DAYS[21], {"GBP": Decimal(1)})
    listed = [
        b for b in halt.morning(tmp_path, DAYS[21])[Blocker.UNREAD] if b.order_id == odd.symbol
    ]
    assert len(listed) == 1 and "price" in listed[0].reason
    assert not [s for s in sent if s.order_id[-1] == odd.symbol[-1]]
    assert [s for s in sent if s.order_id[-1] == "A"][0].filled > 0


def test_a_day_with_a_fill_owed_its_rate_withholds_its_record_and_names_it(tmp_path: Path) -> None:
    """7 Dec, SimCity world 35: a sale on a day no dollar rate was kept was left out of the day's
    money yet counted as dealt: its pounds were lost to every later record (money-fill-no-rate)."""
    dollar, capital, (fri, mon, tue) = Line("U", "US", "USD", 1), ROOM, DAYS[19:22]
    held = tuple(
        Bar(on, Decimal(50), Decimal(52), Decimal(49), Decimal(51), 10**7) for on in DAYS[18:22]
    )
    archive = {dollar: held, YARDSTICK: tuple(replace(bar, close=Decimal(10)) for bar in held)}
    broker, at = Pretend(archive, {}), {"USD": Decimal("0.8"), "GBP": Decimal(1)}
    broker.open(fri)
    book.send(
        tmp_path, broker, Order("1-r-U", dollar, 10, Decimal(50), at["USD"], Decimal(45)), capital
    )
    first = day.run(tmp_path, archive, broker, capital, fri, at)
    broker.open(mon)  #: the morning's rates keep no dollar, and U is sold that day
    book.record_rates(tmp_path, mon, {"GBP": Decimal(1)})
    book.send(tmp_path, broker, Sale("2-r-U", dollar, 10, session=mon), capital)
    sold = book.fills(tmp_path)[-1]
    owed = day.publish(tmp_path, archive, broker, capital, mon)
    named = f"U {sold.execution_id}{day_money.NO_RATE_OWED}"
    assert (owed.profit, owed.mismatches, owed.own, owed.own_worth) == (None, (named,), None, None)
    book.record_rates(tmp_path, mon, {"USD": Decimal("0.8")})  #: kept late: Tuesday counts it
    broker.open(tue)
    late = day.publish(tmp_path, archive, broker, capital, tue)
    #: bought and sold at 50 dollars, 400 pounds: Friday's 8 gained less 1.60 of costs, given back
    #: on Tuesday less the sale's 1.61: the two lose their costs, 3.21, and no more
    assert (first.profit, late.profit, late.own) == (Decimal("6.40"), *[Decimal("-9.61")] * 2)
    assert late.mismatches == () and late.costs.total == Decimal("1.61")


def test_the_evenings_36_zoo_refusals_replayed_each_send_one_share(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """23 Nov: 36 zoo buys (AAPL, TSLA, NVDA) were refused 'one share costs more than the room of
    200 pounds'. Replayed at a share price above that room, each line a round may send
    (paper.MAX_ORDERS, the rest carried) sends one share, together within the zoo's 5,000 pounds."""
    from desk import intraday, paper, strategy  # noqa: PLC0415  # only this test patches the rules

    class _In:
        def step(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002  # a double
            return True

    dear = Decimal(240)
    bars = tuple(Bar(d, dear, dear + 1, dear - 1, dear, 10**7) for d in DAYS[20:22])
    zoo = {Line(f"Z{n}", "LSE", "GBP", 1): bars for n in range(paper.MAX_ORDERS)}
    broker = Pretend(zoo, {})
    broker.open(DAYS[21])
    monkeypatch.setattr(strategy, "STRATEGIES", {})
    monkeypatch.setattr(intraday, "ZOO_DAILY", {"zoo_in": _In})
    monkeypatch.setattr(intraday, "zoo_lines", lambda: tuple(zoo))
    first = {ln: b[:1] for ln, b in zoo.items()}
    answers = day.trade(tmp_path, first, broker, FIVE, DAYS[21], {"GBP": Decimal(1)}, zoo=True)
    assert {(a.filled, a.blocker, a.reason) for a in answers} == {(1, None, None)}
    assert len(answers) == paper.MAX_ORDERS


def test_a_buy_of_the_five_decided_since_his_ruling_is_one_share_and_one_before_is_sized_by_room(
    tmp_path: Path,
) -> None:
    """His 22 Dec ruling (NORTH_STAR T8): the five stay on the paper account at one share each
    until a judged strategy replaces them. 22 Dec, before it, IITU was bought at 1,298 shares. A
    buy decided on a session since is one share; one decided before keeps the room's size, so an
    old buy replays as it was sized."""
    since = venues.sessions("LSE", date(2026, 11, 24), date(2026, 12, 31))[:23]
    assert since[20] == date(2026, 12, 22)
    moved = {
        line: tuple(replace(b, day=since[DAYS.index(b.day)]) for b in bars)
        for line, bars in ARCHIVE.items()
    }
    bought = {}
    for name, (bars, days) in {"before": (ARCHIVE, DAYS), "since": (moved, since)}.items():
        on = days[21]
        before = {k: tuple(b for b in v if b.day < on) for k, v in bars.items()}
        broker = Pretend(bars, {})
        broker.open(on)
        day.trade(tmp_path / name, before, broker, FIVE, on, {"GBP": Decimal(1)}, strangers=True)
        bought[name] = book.positions(tmp_path / name).get("A", 0)
    assert bought["before"] > 1, bought
    assert bought["since"] == 1, bought
