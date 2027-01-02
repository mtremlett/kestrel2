"""A judged strategy's ticket goes down the desk's own road: one share, once, or not at all."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import cast

import pytest
from test_balanced import quiet

from desk import book, day, day_parts, halt, incubation, strategy, tickets, venues
from desk.book_parts import add
from desk.broker import Crash, Fault, Pretend
from desk.command import PREFLIGHTS
from desk.halt import Blocker
from desk.lines import LINES, Line
from desk.orders import Leg, Order, Sale, Settings, charges, pennies, stop_under
from desk.store import Bar

RATES, ROOM = {"GBP": Decimal(1), "USD": Decimal("0.8")}, Settings(Decimal(234_000))
NOW = datetime(2025, 11, 11, 9, tzinfo=UTC)
#: Monday to Friday, sessions of both markets
DAYS = [date(2025, 11, 10) + timedelta(n) for n in range(5)]
GOLD, UK, US = (next(x for x in LINES if x.symbol == s) for s in ("SGLN", "ISF", "VUSA"))
ANSWER = {"strategy": "dual-momentum", "verdict": "passed", "judged": "2025-11-01"}
BLEND = {"strategy": "trend blend", "verdict": "paper trial", "judged": "2025-11-01"}
ID = "20251110-inc_board dual momentum-SGLN"


def _bar(on: date, price: str = "50") -> Bar:
    p = Decimal(price)
    return Bar(on, p, p + 1, p - 1, p, 10**7)


@dataclass
class Home:
    """The desk's folder inside the data's, a pretend broker, and a round of a day."""

    data: Path
    faults: Mapping[str, Fault] = field(default_factory=dict)
    prices: dict[Line, list[Bar]] = field(
        default_factory=lambda: {x: [_bar(d) for d in DAYS] for x in (GOLD, UK, US)}
    )
    broker: Pretend = field(init=False)

    def __post_init__(self) -> None:
        self.root = self.data / "desk"
        self.root.mkdir()
        self.broker = Pretend(self.prices, self.faults)

    def answer(self, *rows: Mapping[str, object]) -> None:
        path = self.data / tickets.BOARD_KEPT
        path.parent.mkdir(exist_ok=True)
        with path.open("a", encoding="utf-8") as out:
            out.writelines(json.dumps(row) + "\n" for row in rows)

    def hand(self, on: date, *made: tuple[Mapping[str, object], str, list[str]]) -> None:
        rows = [
            {"strategy": a["strategy"], "tier": tier, "symbols": symbols, "answer": a}
            | {"judged": tickets.DOLLARS}
            for a, tier, symbols in made
        ]
        words = json.dumps({"day": on.isoformat(), "tickets": rows})
        (self.root / tickets.TICKETS_ON).write_text(words, encoding="utf-8")

    def ready(self, on: date, said: str = "READY") -> None:
        with (self.root / PREFLIGHTS).open("a", encoding="utf-8") as out:
            out.write(f"PREFLIGHT {on:%a %d %b}: {said}. words.\n")

    def round(self, on: date, live: Mapping[str, Decimal] | None = None) -> tuple[book.Sent, ...]:
        saved = {x: [b for b in bars if b.day < on] for x, bars in self.prices.items()}
        given = tickets.handed(self.root)
        return day.trade(self.root, saved, self.broker, ROOM, on, RATES, live=live, handed=given)


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Home:
    """Tuesday morning: a pass handed at Monday's close to hold gold, and the pre-flight READY."""
    monkeypatch.setattr(strategy, "STRATEGIES", {})  #: the desk's own rules decide nothing here
    return _ready(Home(tmp_path))


def _ready(made: Home) -> Home:
    made.answer(ANSWER)
    made.hand(DAYS[0], (ANSWER, "passed", ["SGLN"]))
    made.ready(DAYS[1])
    made.broker.open(DAYS[1])
    return made


def _sound(home: Home, **held: int) -> None:
    """The book, the broker's shares and its stops are one, and each buy was received once."""
    assert book.positions(home.root) == dict(home.broker.holdings()) == held
    assert dict(home.broker.stops()) == held
    ids = home.broker.submitted()
    assert len(ids) == len(set(ids))
    assert book.reconcile(home.root, home.broker) == ()


def _refused(home: Home, on: date, why: str, blocker: Blocker = Blocker.GATE) -> None:
    before = home.broker.submitted()
    (said,) = home.round(on)
    assert (said.filled, said.blocker) == (0, blocker)
    assert why in str(said.reason)
    assert home.broker.submitted() == before
    assert replace(said, asked=0) in [
        book.Sent(b.order_id, b.filled, b.reason, k)
        for k, listed in halt.morning(home.root, on).items()
        for b in listed
    ]


def _closing(home: Home) -> None:
    """Gold's ticket filling at the close, on a day that opens at 49 and closes at 51."""
    path = home.root / tickets.TICKETS_ON
    kept = json.loads(path.read_text(encoding="utf-8"))
    kept["tickets"][0]["fills_at"] = "close"
    path.write_text(json.dumps(kept), encoding="utf-8")
    moved = Bar(DAYS[1], Decimal(49), Decimal(52), Decimal(48), Decimal(51), 10**7)
    home.broker._bars["SGLN", DAYS[1]] = moved


def test_a_close_buyers_ticket_is_sent_one_share_for_the_close_and_not_refused(home: Home) -> None:
    """Part of RB-1034: a ticket that fills at the close goes through the one send as one share
    for the close, under every gate as any ticket, and is never refused for its moment."""
    _closing(home)
    (sent,) = home.round(DAYS[1])
    assert (sent.filled, sent.asked, sent.blocker, sent.reason) == (1, 1, None, None)
    assert home.broker.submitted() == (ID,)
    assert home.broker.resting_stops() == {"SGLN": (1, stop_under(GOLD, Decimal(50)))}
    assert [f.price for f in book.fills(home.root)] == [Decimal(51)]  #: not the open, 49


class _Account:
    """A broker that is not the pretend one, as the paper account is not."""

    def __init__(self, inner: Pretend) -> None:
        self.inner = inner

    def __getattr__(self, name: str) -> object:
        return getattr(self.inner, name)


def test_a_close_buyers_ticket_is_not_bought_at_the_next_open_and_says_why_by_name(
    home: Home,
) -> None:
    """Part of RB-1034: an account that cannot yet send for the close is never sent it, to
    fill at once as another strategy would; the round says so by the order's name."""
    _closing(home)
    home.broker = cast(Pretend, _Account(home.broker))
    _refused(home, DAYS[1], f"{ID}: not sent, this account cannot yet")
    assert ID not in book.reached(home.root)  #: it never left the desk
    assert dict(home.broker.holdings()) == {}


def test_a_ticket_is_one_share_under_its_stop_on_its_own_strategys_line_and_sent_once(
    home: Home,
) -> None:
    (sent,) = home.round(DAYS[1])
    assert (sent.order_id, sent.filled, sent.asked, sent.blocker) == (ID, 1, 1, None)
    assert home.broker.resting_stops() == {"SGLN": (1, stop_under(GOLD, Decimal(50)))}
    assert home.round(DAYS[1]) == ()  #: the round again, its position held
    home.hand(DAYS[1], (ANSWER, "passed", ["SGLN"]))
    home.ready(DAYS[2])
    home.broker.open(DAYS[2])
    assert home.round(DAYS[2]) == ()  #: a new day's ticket for what it holds buys nothing
    _sound(home, SGLN=1)
    (kept,) = book.chains(home.root)
    assert (kept.order_id, kept.strategy, kept.filled) == (ID, "inc_board dual momentum", 1)
    assert day_parts.standing(home.root, DAYS[1]).new_lines == 0  #: none of the desk's own


def test_without_the_file_nothing_is_sent_and_the_desk_is_as_before(home: Home) -> None:
    (home.root / tickets.TICKETS_ON).unlink()
    assert home.round(DAYS[1]) == ()
    assert home.broker.submitted() == ()


def test_nothing_is_bought_on_a_no_go_or_with_no_pre_flight_today(home: Home) -> None:
    home.ready(DAYS[1], "NO-GO")
    _refused(home, DAYS[1], "the pre-flight is NO-GO")
    (home.root / PREFLIGHTS).write_text("", encoding="utf-8")
    home.ready(DAYS[0])
    _refused(home, DAYS[1], "no pre-flight has answered today")
    (home.root / PREFLIGHTS).unlink()
    _refused(home, DAYS[1], "no pre-flight has answered today")


def test_nothing_is_sent_under_a_halt_or_the_kill_switch(home: Home) -> None:
    called = halt.call(home.root, NOW, "stopped")
    _refused(home, DAYS[1], "a halt is in force", Blocker.HALT)
    halt.lift(home.root, called, NOW, "over")
    book.turn(home.root, book.Switch.ON, NOW, "pulled")
    _refused(home, DAYS[1], "the kill switch is on", Blocker.KILL)


def _record(home: Home, on: date, profit: str | None, inc: str | None = None) -> None:
    """One published record of the desk, its own side's profit the whole of it. None: its whole
    book was not the broker's, the desk's own side priced at 0, the tickets' side (inc) as given."""
    made, gap = (Decimal(profit), ()) if profit else (None, ("ISF",))
    side = None if inc is None else Decimal(inc)
    nil = day_parts.Record(
        on, made, book._NONE, Decimal(0), gap, Decimal(0), 0, own=made or Decimal(0), inc=side
    )
    add(home.root / day_parts.RECORDS, day_parts.HEADER, [day_parts._row(nil)])


@pytest.mark.parametrize(
    ("profit", "why"),
    [("-9400", "the day-loss limit"), ("-9300", None)],
)
def test_nothing_is_bought_when_the_desks_own_loss_limit_is_met(
    home: Home, profit: str, why: str | None
) -> None:
    """4% of 234,000 pounds is 9,360: lost on Monday it stops Tuesday's ticket as it stops
    the desk's own buys, a little less does not."""
    _record(home, DAYS[0], profit)
    if why:
        _refused(home, DAYS[1], why)
    else:
        assert home.round(DAYS[1])[0].filled == 1


def test_nothing_is_bought_on_stale_prices_the_judges_or_the_lines(home: Home) -> None:
    home.hand(DAYS[0] - timedelta(3), (ANSWER, "passed", ["SGLN"]))
    _refused(home, DAYS[1], "decided on the close of 2025-11-07", Blocker.UNREAD)
    home.hand(DAYS[1], (ANSWER, "passed", ["SGLN"]))  #: a close not yet made
    _refused(home, DAYS[1], "decided on the close of 2025-11-11", Blocker.UNREAD)
    home.hand(DAYS[0], (ANSWER, "passed", ["SGLN"]))
    del home.prices[GOLD][0]  #: gold's own bar of the session before is not held
    assert home.round(DAYS[1]) == ()
    assert home.broker.submitted() == ()


def test_a_live_price_far_from_the_close_meets_the_desks_own_gate(home: Home) -> None:
    before = home.broker.submitted()
    (said,) = home.round(DAYS[1], {"SGLN": Decimal(44)})
    assert said.blocker is Blocker.GATE
    assert home.broker.submitted() == before


@pytest.mark.parametrize("live", [None, Decimal(5000)])
def test_a_price_in_pence_buys_nothing(home: Home, live: Decimal | None) -> None:
    """RB-388: gold at 50 pounds told as 5,000 pence, as the last close or as the live price."""
    if live is None:
        home.prices[GOLD][:1] = [_bar(date(2025, 11, 7)), _bar(DAYS[0], "5000")]
        _refused(home, DAYS[1], "its unit looks wrong")
    else:
        assert home.round(DAYS[1], {"SGLN": live}) == ()
        (listed,) = halt.morning(home.root, DAYS[1])[Blocker.UNREAD]
        assert "its price is not tradeable" in listed.reason
        assert home.broker.submitted() == ()


def test_a_line_falling_against_the_trend_filter_is_refused_as_every_buy_is(home: Home) -> None:
    """The desk's own trend filter (desk.trend), asked of a ticket too."""
    days = venues.sessions("LSE", date(2024, 6, 3), DAYS[0])
    fall = [_bar(on, f"{150 - n * 100 / len(days):.2f}") for n, on in enumerate(days)]
    home.prices[GOLD][:1] = fall
    _refused(home, DAYS[1], "SGLN closed under its 200-day average")


def test_nothing_is_bought_once_the_strategy_has_a_newer_answer(home: Home) -> None:
    home.answer(ANSWER | {"verdict": "refused"}, BLEND)
    _refused(home, DAYS[1], "its newest answer is not the one its ticket was made on")


def test_a_strategy_with_no_kept_answer_buys_nothing(home: Home) -> None:
    (home.data / tickets.BOARD_KEPT).unlink()
    _refused(home, DAYS[1], "its newest answer is not the one its ticket was made on")


def test_the_incubations_own_limits_hold_lines_open_and_no_line_twice(
    home: Home, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(incubation, "MOST_OPEN", 2)  #: reached by three tickets, not eleven
    home.answer(BLEND)
    home.hand(
        DAYS[0], (ANSWER, "passed", ["SGLN", "ISF", "VUSA"]), (BLEND, "paper trial", ["SGLN"])
    )
    said = home.round(DAYS[1])
    assert [(s.filled, s.blocker) for s in said] == [
        (1, None),
        (1, None),
        (0, Blocker.GATE),
        (0, Blocker.HELD),
    ]
    assert "2 open, at most 2" in str(said[2].reason)
    _sound(home, SGLN=1, ISF=1)


def test_a_line_the_desk_does_not_trade_is_named_and_the_others_go(home: Home) -> None:
    home.hand(DAYS[0], (ANSWER, "passed", ["VTI", "SGLN"]))
    assert [s.order_id for s in home.round(DAYS[1])] == [ID]
    (listed,) = halt.morning(home.root, DAYS[1])[Blocker.GATE]
    assert "VTI" in listed.reason and "not a line the desk trades" in listed.reason


def _next(home: Home, on: date) -> tuple[book.Sent, ...]:
    home.ready(on)
    home.broker.open(on)
    quiet(home.root, on)
    return home.round(on)


def test_it_is_sold_when_the_strategy_leaves_the_line_whatever_stops_a_buy(home: Home) -> None:
    home.round(DAYS[1])
    home.hand(DAYS[1], (ANSWER, "passed", ["ISF"]))
    assert [s.filled for s in home.round(DAYS[1])] == [0]  #: bought today: its sale waits
    assert book.positions(home.root) == {"SGLN": 1}
    halt.call(home.root, NOW, "stopped")
    sold, bought = _next(home, DAYS[2])
    assert (sold.order_id, sold.filled) == ("20251111-inc_board dual momentum-SGLN", 1)
    assert (bought.filled, bought.blocker) == (0, Blocker.HALT)
    _sound(home)


@pytest.mark.parametrize(
    ("profit", "inc", "on", "blocked"),
    [(None, None, 1, True), (None, "0", 1, False), ("5", None, 1, False), (None, None, 0, False)],
)
def test_no_ticket_is_bought_after_a_day_whose_tickets_side_has_no_profit_and_a_sale_still_goes(
    home: Home, profit: str | None, inc: str | None, on: int, blocked: bool
) -> None:
    """RB-1005: Tuesday's record has no whole profit and no figure for the tickets' side, so
    Wednesday's new ticket is refused naming Tuesday, and the line no longer wanted is sold; a
    tickets' side priced, a whole profit, or last week's record (a Sunday) changes nothing."""
    home.round(DAYS[1])
    home.hand(DAYS[1], (ANSWER, "passed", ["ISF"]))
    _record(home, DAYS[1] if on else DAYS[0] - timedelta(1), profit, inc)
    sold, bought = _next(home, DAYS[2])
    assert (sold.order_id, sold.filled) == ("20251111-inc_board dual momentum-SGLN", 1)
    assert (bought.filled, bought.blocker) == ((0, Blocker.GATE) if blocked else (1, None))
    assert ("2025-11-11" in str(bought.reason)) is blocked
    assert book.positions(home.root) == ({} if blocked else {"ISF": 1})


@pytest.mark.parametrize("how", ["dropped", "refused", "file gone", "lapsed"])
def test_it_is_sold_when_the_strategy_loses_its_standing(home: Home, how: str) -> None:
    home.round(DAYS[1])
    if how == "dropped":
        home.hand(DAYS[1])
    elif how == "refused":
        home.answer(ANSWER | {"verdict": "refused"})
    elif how == "file gone":
        (home.root / tickets.TICKETS_ON).unlink()
    else:
        home.hand(DAYS[0] - timedelta(14), (ANSWER, "passed", ["SGLN"]))
    sold, *rest = _next(home, DAYS[2])
    assert (sold.order_id, sold.filled) == ("20251111-inc_board dual momentum-SGLN", 1)
    assert [r.filled for r in rest] == [0] * len(rest)  #: a file still naming it buys nothing
    _sound(home)


@pytest.mark.parametrize(
    ("how", "why"),
    [
        ("dropped", "no longer names SGLN"),
        ("refused", "refused"),
        ("file gone", "no tickets file"),
        ("lapsed", "lapsed"),
    ],
)
def test_every_sale_of_a_ticket_keeps_its_reason_once(home: Home, how: str, why: str) -> None:
    home.round(DAYS[1])
    if how == "dropped":
        home.hand(DAYS[1], (ANSWER, "passed", ["ISF"]))
    elif how == "refused":
        home.answer(ANSWER | {"verdict": "refused"})
    elif how == "file gone":
        (home.root / tickets.TICKETS_ON).unlink()
    else:
        home.hand(DAYS[0] - timedelta(14), (ANSWER, "passed", ["SGLN"]))
    sold, *_ = _next(home, DAYS[2])
    assert sold.filled == 1
    rows = (home.root / tickets.SOLD_ON).read_text(encoding="utf-8").splitlines()
    assert rows[0] == "order,strategy,why"
    (row,) = rows[1:]
    assert row.startswith(f"{sold.order_id},dual momentum,")
    assert why in row


def test_a_file_a_day_or_two_old_or_answered_again_alike_sells_nothing(home: Home) -> None:
    home.round(DAYS[1])
    home.answer(ANSWER | {"judged": "later"})
    assert _next(home, DAYS[2]) == () == _next(home, DAYS[3])
    _sound(home, SGLN=1)


def test_an_incubating_rules_own_holding_is_left_alone(home: Home) -> None:
    order = incubation.buy(
        home.root,
        strategy.Decision("rsi2_pullback", "ISF", DAYS[0], strategy.Action.BUY),
        *(UK, Decimal(50), Decimal(1), None),
    )
    book.send(home.root, home.broker, order, incubation.SMALL)
    home.hand(DAYS[1])
    assert _next(home, DAYS[2]) == ()


@pytest.mark.parametrize("fault", [Fault.CRASH, Fault.STRAND, Fault.RESTART])
def test_a_desk_that_dies_mid_send_starts_again_with_one_share_and_one_stop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fault: Fault
) -> None:
    monkeypatch.setattr(strategy, "STRATEGIES", {})
    home = _ready(Home(tmp_path, {"SGLN": fault}))
    with pytest.raises(Crash):
        home.round(DAYS[1])
    for _ in range(3):
        home.round(DAYS[1])
    _sound(home, SGLN=1)
    home.hand(DAYS[1], (ANSWER, "passed", ["SGLN"]))
    assert _next(home, DAYS[2]) == ()
    _sound(home, SGLN=1)


@pytest.mark.parametrize("fault", [Fault.DISCONNECT, Fault.REJECT])
def test_a_buy_the_broker_never_took_leaves_nothing_and_a_lost_link_is_sent_again_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fault: Fault
) -> None:
    monkeypatch.setattr(strategy, "STRATEGIES", {})
    home = _ready(Home(tmp_path, {"SGLN": fault}))
    (said,) = home.round(DAYS[1])
    assert (said.filled, said.blocker) == (0, Blocker.BROKER)
    _sound(home)
    home.round(DAYS[1])
    home.round(DAYS[1])
    _sound(home, **({"SGLN": 1} if fault is Fault.DISCONNECT else {}))


def test_a_link_lost_after_the_fill_never_buys_a_second_share(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(strategy, "STRATEGIES", {})
    home = Home(tmp_path)
    home.broker = Pretend(home.prices, {}, link_breaks=("SGLN",))
    _ready(home)
    home.round(DAYS[1])
    home.round(DAYS[1])
    home.round(DAYS[1])
    _sound(home, SGLN=1)


@pytest.mark.parametrize("fault", [Fault.CRASH, Fault.STRAND, Fault.RESTART, Fault.DISCONNECT])
def test_a_desk_that_dies_or_loses_the_link_mid_sale_ends_flat_with_no_stop_left(
    home: Home, fault: Fault
) -> None:
    home.round(DAYS[1])
    home.hand(DAYS[1])
    home.broker._faults["SGLN"] = fault
    home.broker.open(DAYS[2])
    if fault is Fault.DISCONNECT:
        assert home.round(DAYS[2])[0].blocker is Blocker.BROKER
    else:
        with pytest.raises(Crash):
            home.round(DAYS[2])
    for _ in range(3):
        home.round(DAYS[2])
    _sound(home)


def test_a_stopped_out_share_is_not_bought_again_that_day(home: Home) -> None:
    home.round(DAYS[1])
    _record(home, DAYS[1], "0")
    home.prices[GOLD][2] = _bar(DAYS[2], "40")
    home.broker._bars["SGLN", DAYS[2]] = home.prices[GOLD][2]
    home.hand(DAYS[1], (ANSWER, "passed", ["SGLN"]))
    (said,) = _next(home, DAYS[2])
    assert said.blocker is Blocker.HELD
    assert "was sold this morning" in str(said.reason)
    _sound(home)


def test_every_ticket_sent_is_kept_once_with_what_its_strategy_was_judged_in(home: Home) -> None:
    home.broker._faults["SGLN"] = Fault.DISCONNECT
    for _ in range(3):  #: lost, sent again, then held
        home.round(DAYS[1])
    rows = (home.root / tickets.SENT_ON).read_text(encoding="utf-8").splitlines()
    assert rows == [
        "order,strategy,tier,judged,currency",
        f"{ID},dual momentum,passed,{tickets.DOLLARS},0.00",
    ]


def test_a_ticket_that_does_not_say_what_it_was_judged_in_is_refused(home: Home) -> None:
    path = home.root / tickets.TICKETS_ON
    kept = json.loads(path.read_text(encoding="utf-8"))
    for odd in ({}, {"judged": ""}, {"judged": None}):
        row = {k: v for k, v in kept["tickets"][0].items() if k != "judged"} | odd
        path.write_text(json.dumps(kept | {"tickets": [row]}), encoding="utf-8")
        with pytest.raises(ValueError, match="judged"):
            tickets.handed(home.root)


@pytest.mark.parametrize(
    "words",
    [
        "{",
        "[]",
        '{"day": "2025-11-10"}',
        '{"day": "soon", "tickets": []}',
        '{"day": "2025-11-10", "tickets": [{"strategy": "a", "tier": "maybe", "symbols": ["ISF"],'
        ' "answer": {}, "judged": "x"}]}',
        '{"day": "2025-11-10", "tickets": [{"strategy": "a", "tier": "passed", "symbols": "ISF",'
        ' "answer": {}, "judged": "x"}]}',
        '{"day": "2025-11-10", "tickets": [{"strategy": "a", "tier": "passed", "symbols": ["X-Y"],'
        ' "answer": {}, "judged": "x"}]}',
        '{"day": "2025-11-10", "tickets": [{"strategy": "a-b", "tier": "passed", "symbols": [],'
        ' "answer": {}, "judged": "x"}, {"strategy": "a b", "tier": "passed",'
        ' "symbols": [], "answer": {}, "judged": "x"}]}',
    ],
)
def test_a_file_that_cannot_be_read_whole_is_refused_by_name(home: Home, words: str) -> None:
    (home.root / tickets.TICKETS_ON).write_text(words, encoding="utf-8")
    with pytest.raises(ValueError, match=tickets.TICKETS_ON):
        tickets.handed(home.root)


def test_the_days_used_are_sessions_of_both_markets() -> None:
    for venue in ("LSE", "US"):
        assert list(venues.sessions(venue, DAYS[0], DAYS[-1])) == DAYS


def test_a_ticket_and_every_send_told_what_a_line_trades_meet_the_one_per_cent_gate(
    home: Home,
) -> None:
    """The gate on the send path itself: over 1% of the pounds the line traded, or on a line whose
    trade is not known, a buy is refused by name, and nothing leaves; a sale never is."""
    big = Order("20251110-x-SGLN", GOLD, 4, Decimal(50), Decimal(1), Decimal(45), session=DAYS[0])
    before = home.broker.submitted()
    for traded in (Decimal(19_999), Decimal(0)):
        with pytest.raises(halt.Stopped, match="1% of the") as no:
            book.send(home.root, home.broker, big, ROOM, traded=traded)
        assert no.value.blocker is Blocker.GATE and home.broker.submitted() == before
    assert book.send(home.root, home.broker, big, ROOM, traded=Decimal(20_000)).filled == 4
    sale = Sale("20251111-x-SGLN", GOLD, 4, session=DAYS[1])
    home.broker.open(DAYS[2])
    assert book.send(home.root, home.broker, sale, ROOM, traded=Decimal(0)).filled == 4


@pytest.mark.parametrize("volume", [0, 99])
def test_a_ticket_on_a_line_that_trades_too_little_or_nothing_known_is_refused_by_the_gate(
    home: Home, volume: int
) -> None:
    """One share at 50 pounds is over 1% of 99 shares traded."""
    home.prices[GOLD][0] = replace(_bar(DAYS[0]), volume=volume)
    _refused(home, DAYS[1], "1% of the")


def test_every_ticket_shows_its_currency_cost_and_every_close_a_reason(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A ticket on a dollar line keeps the pounds its conversion costs, one on a pound line none."""
    monkeypatch.setattr(strategy, "STRATEGIES", {})
    apple = next(x for x in LINES if x.symbol == "AAPL")
    made = Home(tmp_path)
    made.prices[apple] = [_bar(d) for d in DAYS]
    made.broker = Pretend(made.prices, made.faults)
    _ready(made)
    made.hand(DAYS[0], (ANSWER, "passed", ["SGLN", "AAPL"]))
    sent = made.round(DAYS[1])
    assert sorted(s.filled for s in sent) == [1, 1], sent
    paid = pennies(charges(apple, Leg.BUY, 1, Decimal(50), RATES["USD"]).currency)
    assert paid > 0
    rows = (made.root / tickets.SENT_ON).read_text(encoding="utf-8").splitlines()
    apple_id = ID.replace("SGLN", "AAPL")
    assert rows[0] == "order,strategy,tier,judged,currency"
    assert sorted(rows[1:]) == sorted(
        [
            f"{ID},dual momentum,passed,{tickets.DOLLARS},0.00",
            f"{apple_id},dual momentum,passed,{tickets.DOLLARS},{paid}",
        ]
    )


def test_a_ticket_names_when_its_strategy_fills_and_an_unmeetable_moment_is_refused(
    tmp_path: Path,
) -> None:
    root = tmp_path / "desk"
    root.mkdir()

    def row(name: str, **more: object) -> dict[str, object]:
        base: dict[str, object] = {
            "strategy": name,
            "tier": "paper trial",
            "symbols": ["GLD"],
            "answer": {"verdict": "paper trial"},
            "judged": tickets.DOLLARS,
        }
        return base | more

    def write(*rows: dict[str, object]) -> None:
        kept = {"day": "2026-12-24", "tickets": list(rows)}
        (root / tickets.TICKETS_ON).write_text(json.dumps(kept), encoding="utf-8")

    write(row("closer", fills_at="close"), row("opener"))
    got = {t.strategy: t.fills_at for t in tickets.handed(root).tickets}
    assert got == {"closer": "close", "opener": "next open"}
    write(row("noon buyer", fills_at="noon"))
    with pytest.raises(ValueError, match="noon buyer.*noon"):
        tickets.handed(root)
