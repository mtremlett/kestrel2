"""The conformance trades as a command: the run's orders, the run at the pretend broker word
for word, a step that fails, the real stop put above the market, and the command's gates, with
the archive, the Gateway and the paper broker played at their own doors."""

from __future__ import annotations

import csv
from collections.abc import Callable
from contextlib import suppress
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from itertools import zip_longest
from pathlib import Path
from types import SimpleNamespace

import pytest
import test_paper
from test_reports import CENT

from desk import (
    archive,
    bars,
    book,
    clearance,
    command,
    conformance,
    conformance_tape,
    history,
    keeper,
    listing,
    live,
    paper,
    placing,
    risk,
)
from desk import conformance_parts as parts
from desk.broker import Disconnected, Fill, Pretend, Report
from desk.command import CAPITAL
from desk.lines import LINES, REFERENCE, Line
from desk.listing import Listing, Unlisted
from desk.orders import Order, Refused, Sale, Settings
from desk.spans import Five
from desk.store import Bar

MON, FRI = datetime(2026, 11, 16, 10, 5, tzinfo=UTC), date(2026, 11, 13)
EQQQ, ISF = (next(x for x in LINES if x.symbol == s) for s in ("EQQQ", "ISF"))
SPY = next(x for x in REFERENCE if x.symbol == "SPY")  #: a line the desk may not hold
FX = {"GBP": Decimal(1), "USD": Decimal("0.8")}
#: Friday's close and shares traded: ISF traded the most money, 44 million pounds to EQQQ's 30
LAST = {"EQQQ": (10, 3_000_000), "ISF": (110, 400_000), "SPY": (750, 9)}
LISTED: dict[str, Listing | Unlisted] = {
    "EQQQ": Listing(EQQQ, "2", "LSEETF", 1, CENT),
    "ISF": Listing(ISF, "3", "LSEETF", 100, CENT),  # priced in pence at the broker
    "SPY": Listing(SPY, "4", "ARCA", 1, CENT),
}
HOME = Path("data")
STAMP = "1005"  # an id carries its run's minute: a second run of the day sends afresh
ZOO = "20261113-zoo_conf{}lse1005-ISF"
ID, NO = "20261113-conf{}lse1005-ISF", "20261113-conf0lse1005-SPY"
NONE = "fills: none; held: none; stops: none"


@pytest.fixture(autouse=True)
def _reference_lines_outside_lines(monkeypatch: pytest.MonkeyPatch) -> None:
    """SPY and QQQ are planted out of LINES, as they will leave it: every run below must read
    them from REFERENCE (the refusal step, the listings, the put-back)."""
    monkeypatch.setattr(parts, "LINES", tuple(x for x in LINES if x not in REFERENCE))


def _pretend(shares: int) -> dict[str, str]:
    """The run's words at the broker, its second buy of so many shares (each run's is one)."""
    return {
        "a refusal": f"{NO}: not sent, SPY is recorded as a line no stocks and shares ISA "
        f"can hold; {NONE}",
        "a market buy at the open, its stop resting": f"{ID.format(1)}: 1 of 1 shares done; "
        f"fills: {ID.format(1)} +1 at 110; held: ISF 1; stops: ISF 1",
        "a stop gone missing, put back by the desk's own recovery": "stop cancelled, put back "
        "at 99.00; fills: none; held: ISF 1; stops: ISF 1",
        "a sale, the stop cancelled first": f"{ID.format(2)}: 1 of 1 shares done; fills: "
        f"{ID.format(2)} -1 at 110; held: none; stops: none",
        "a zoo buy under its stop": f"{ZOO.format(4)}: 1 of 1 shares done; "
        f"fills: {ZOO.format(4)} +1 at 110; held: ISF 1; stops: ISF 1",
        "its stop moved, then the share sold": f"stop moved to 98.01; {ZOO.format(5)}: 1 of 1 "
        f"shares done; fills: {ZOO.format(5)} -1 at 110; held: none; stops: none",
        "a second market buy, for the stop to sell": f"{ID.format(3)}: {shares} of {shares} "
        f"shares done; fills: {ID.format(3)} +{shares} at 110; held: ISF {shares}; "
        f"stops: ISF {shares}",
        "the stop triggered": f"done; fills: {ID.format(3)}-stop -{shares} at 99.00; "
        "held: none; stops: none",
        "the account left as found": f"nothing to put back; {NONE}",
    }


#: What the broker's list of the day's ended orders says of two it cancelled: one gives its
#: words (Monday's tape: the real broker's rejection of SPY, before the gate refused it), one none.
WHY = {"20261113-conf0lse1005-SPY": "Rejected: no retail trading", "20261113-conf1lse1005-ISF": ""}

PRETEND = _pretend(1)  #: the words of a run as it is planned: one share a buy (O661)


def _fetch(line: Line, before: date) -> tuple[Bar, ...]:
    close, traded = LAST.get(line.symbol, (50, 1))
    return (Bar(FRI, *(Decimal(close),) * 4, traded),) if before > FRI else ()


def _today(line: Line, read: datetime = MON) -> tuple[Five, ...]:
    """The line's price of today in the store's five-minute bars: Friday's close, unmoved, its
    bar ended on the last five-minute mark as the store is read."""
    start = read - timedelta(minutes=5 + read.minute % 5, seconds=read.second)
    return (Five(start, *(Decimal(LAST.get(line.symbol, (50, 1))[0]),) * 4, 1),)


def _store(patch: pytest.MonkeyPatch, fetch: Callable[[Line, date], tuple[Bar, ...]]) -> None:
    """The desk's store holds what fetch says, and a price of today; the archive is never asked."""
    patch.setattr(bars, "five", lambda _path, line, _since, until: _today(line, until))
    patch.setattr(archive, "fetch", lambda *_: pytest.fail("the archive was asked"))
    patch.setattr(
        keeper, "saved", lambda _h, day, lines: ({x: fetch(x, day) for x in lines}, set())
    )


def _plan(patch: pytest.MonkeyPatch) -> conformance.Plan:
    _store(patch, _fetch)
    return conformance.plan([EQQQ, ISF], SPY, MON.date(), FX, STAMP, HOME)


def _market(run: conformance.Plan, *lines: Line) -> Pretend:
    """A broker at the paper broker's door: today's market in the lines given, at Friday's
    closes, and tomorrow's, which falls a tenth."""
    bars = {}
    for line in lines:
        at = Decimal(LAST[line.symbol][0])
        fallen = Bar(run.today + timedelta(days=1), at, at, at * Decimal("0.9"), at, 0)
        bars[line] = (Bar(run.today, at, at, at, at, 0), fallen)
    broker = Pretend(bars, {})
    broker.open(run.today)
    return broker


def test_the_runs_desk_size_buy_is_sized_within_the_open_risk_cap_the_gate_holds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """MSTR, 11 Dec: the room's shares took open risk past 3%; the gate refused the run's buy."""
    at: Callable[[Order], Decimal] = lambda o: o.quantity * (o.price - o.stop)  # noqa: E731
    one, cap = _plan(monkeypatch).second, Decimal("0.01")
    whole = replace(one, quantity=int(CAPITAL / 5 // one.price))  #: the desk's size, as it was
    assert risk.open_risk_limit({}, at(whole), CAPITAL, cap)
    monkeypatch.setattr(parts, "ROOM", Settings(CAPITAL, open_risk=cap))
    capped = conformance.plan([EQQQ, ISF], SPY, MON.date(), FX, STAMP, HOME).second
    assert capped.quantity == 1  #: one share, whatever the room and the cap (O661)
    assert not risk.open_risk_limit({}, at(capped), CAPITAL, cap)


def test_a_line_with_no_price_of_today_is_never_drawn(monkeypatch: pytest.MonkeyPatch) -> None:
    """MSTR, 3 Dec 15:24: the store held no bar of today, so its stop was sized at 75.573 from
    the 83.97 close while it traded 71.85, and the buy's stop sold at once. A line whose price
    today is unknown is never drawn: the plan draws another, with none left one refusal."""
    run = _plan(monkeypatch)  #: ISF traded the most money
    monkeypatch.setattr(bars, "five", lambda _p, line, *_: _today(line) if line == EQQQ else ())
    assert run.second.line == ISF
    assert conformance.plan([EQQQ, ISF], SPY, MON.date(), FX, STAMP, HOME).second.line == EQQQ
    with pytest.raises(Refused, match="ISF: the store holds no price of today"):
        conformance.plan([ISF], SPY, MON.date(), FX, STAMP, HOME)


def test_conformance_holds_with_spy_and_qqq_out_of_lines(monkeypatch: pytest.MonkeyPatch) -> None:
    run = _plan(monkeypatch)
    assert conformance.pretend(run) == _pretend(run.second.quantity)


def test_a_link_lost_after_the_limit_was_sent_cancels_it_when_the_link_is_back_and_the_run_ends_clean(  # noqa: E501 the card names this check
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # 18 Dec 20:55: the US run lost its link after its MU limit was sent; the limit stayed working
    _store(monkeypatch, _fetch)
    lines = ([EQQQ, ISF], SPY, MON.date(), FX, STAMP, HOME)
    run = next(r for r in (conformance.plan(*lines, seed=s) for s in range(12)) if r.rest)
    rest = run.rest
    assert rest is not None
    broker, dropped = _market(run, *{ISF, rest.line}), list[str]()
    cancel = broker.cancel

    def lost_once() -> tuple[str, ...]:
        if not dropped:  # the link drops once, just after the limit was sent
            dropped.append("2157")
            raise Disconnected("2157: Sec-def data farm connection is broken")
        return tuple(cancel())

    monkeypatch.setattr(broker, "cancel", lost_once)
    said = dict[str, str]()
    side = conformance.Side(tmp_path, broker, lambda: (), lambda _: None)
    assert conformance.live(side, run, said.__setitem__) == [parts.UNFILLED_LIMIT]
    assert said[parts.UNFILLED_LIMIT].startswith(parts.SKIPPED)
    assert f"{rest.order_id} cancelled" in said[parts.UNFILLED_LIMIT]  # the cancel said
    assert not [n for n, v in said.items() if v.startswith(conformance.FAILED)]
    assert (broker.working(), broker.stops(), broker.holdings()) == ((), (), ())


def test_a_link_lost_inside_one_conformance_step_skips_it_by_name_and_the_rest_run(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    def dropped(*_: object) -> None:
        raise Disconnected("2110")

    run, said = _plan(monkeypatch), dict[str, str]()
    broker = _market(run, ISF)
    monkeypatch.setattr(broker, "restop", dropped)
    side = conformance.Side(tmp_path, broker, lambda: (), lambda _: None)
    moved = "its stop moved, then the share sold"
    assert conformance.live(side, run, said.__setitem__) == [moved]
    assert said[moved] == f"{parts.SKIPPED}2110 (order {ZOO.format(5)})"
    assert not said["a second market buy, for the stop to sell"].startswith("not tried")
    assert said["the account left as found"].startswith(ID.format(9))


def test_no_order_goes_while_the_check_names_anything_and_after_a_step_fails_only_the_last_is_tried(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    run, said = _plan(monkeypatch), dict[str, str]()
    broker, last = _market(run, ISF), "the account left as found"
    side = conformance.Side(tmp_path, broker, lambda: ("EQQQ: held by a hand",), lambda _: None)
    first = "a market buy at the open, its stop resting"
    assert conformance.live(side, run, said.__setitem__) == [first, last]
    named = "not sent, the day's check named: EQQQ: held by a hand"
    assert said[first] == f"FAILED, Refused: {ID.format(1)}: {named}"
    assert {said[step] for step in list(said)[2:-1]} == {conformance.UNTRIED}
    assert said[last].startswith("FAILED, ValueError: the account is not as found: the book holds")
    assert "EQQQ: held by a hand" in said[last] and broker.submitted() == ()


def test_a_zoo_buy_mid_run_never_moves_the_runs_own_shares(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    listed, run = LISTED["ISF"], _plan(monkeypatch)
    shares, name = Decimal(run.second.quantity), f"{ID.format(3)}-stop"
    assert isinstance(listed, Listing)
    paid = Fill("0001", ID.format(3), "ISF", run.second.quantity, Decimal("110.004"), MON.date())
    sold = Fill("0002", name, "ISF", -run.second.quantity, Decimal("115.5"), MON.date())
    book._record(tmp_path, [paid])
    now, fills, settled = shares + 7, [paid], list[object]()  #: the zoo bought 7 of the line

    def account(_door: paper.Door) -> paper.Account:
        return paper.Account((paper.Holding("DU1", "ISF", "STK", "GBP", now),), ())

    monkeypatch.setattr(paper, "read", account)
    monkeypatch.setattr(placing.Paper, "fills", lambda _: tuple(fills))
    monkeypatch.setattr(placing.Paper, "settle", lambda _, *asked: settled.append(asked))
    door = paper.Door(conformance.CLIENT)
    adapter = placing.Paper(LISTED, tmp_path, lambda: MON, door)

    def wait(_: float) -> None:  #: the raised stop sells the run's shares; the zoo buys more
        nonlocal now
        fills.append(sold)
        now += 3

    fall = conformance._raised(adapter, tmp_path, listed, wait, door)
    assert fall(run.second) is None
    stops = [asked[3] for asked in settled if isinstance(asked, tuple)]
    assert stops == [placing.Stop(shares, Decimal("11550.00"), name), None]


def _desk(
    shares: int = 5,
    *,
    moves: bool = False,
    stops: bool = True,
    holds: bool = True,
    client: int = paper.DESK,
) -> Callable[[paper.Door], paper.Account]:
    """The account as the gateway gives it: the desk holds ISF, and its (or the zoo's)
    stop rests; read again after the run, a holding of the desk's has moved, or not."""
    held = [paper.Holding("DU1", "ISF", "STK", "GBP", Decimal(shares))][: int(holds)]
    left, at = Decimal(shares), Decimal(100)
    stop = paper.Resting(
        "1", "9", str(client), "DU1", "ISF", "SELL", left, "STP", "3", "d", "P", left, at
    )
    reads = iter(
        [
            paper.Account(tuple(held), (stop,) * stops),
            paper.Account(() if moves else tuple(held), ()),
        ]
    )
    return lambda _door: next(reads, paper.Account(tuple(held), (stop,) * stops))


def _world(
    patch: pytest.MonkeyPatch, found: tuple[str, ...] = (), sells: bool = True, late: bool = False
) -> Pretend:
    """The archive, a Gateway that greets, a check that names what is given, and the pretend
    broker at the paper broker's door, its stop selling when the market is made to reach it."""
    broker = _market(_plan(patch), ISF, SPY, EQQQ)

    def fall(order: Order) -> None:
        if late:  # the stop sold, and the step failed all the same: nothing is left to put back
            broker.open(MON.date() + timedelta(days=1))
        if not sells or late:
            raise TimeoutError(f"{order.order_id}-stop: it has not sold")
        broker.open(MON.date() + timedelta(days=1))

    patch.setattr(
        command,
        "rates",
        lambda home, _day: FX
        if home.name not in ("desk", "conformance")
        else pytest.fail(f"rates given a records folder, not the store's home: {home}"),
    )
    patch.setattr(
        keeper, "saved", lambda _home, day, lines: ({x: _fetch(x, day) for x in lines}, frozenset())
    )
    patch.setattr(paper, "dial", lambda _talk: paper.Account((), ()))
    patch.setattr(listing, "read", lambda _lines, _door: LISTED)
    patch.setattr(
        clearance, "check", lambda _root, now, door: _seen(door) or clearance.Check(now, found)
    )
    patch.setattr(placing, "Paper", lambda _list, _root, _clock, door: _seen(door) or broker)
    patch.setattr(conformance, "_raised", lambda *_: fall)
    patch.setattr(conformance, "reasons", lambda door: _seen(door) | WHY)
    return broker


def _run(root: Path, now: datetime, market: str) -> int:
    return conformance.main(["--conformance", market], {"KESTREL2_DATA": str(root)}, lambda: now)


def _run_soak(root: Path, now: datetime, market: str) -> int:
    return conformance.main(
        ["--conformance", market, "--soak"], {"KESTREL2_DATA": str(root)}, lambda: now
    )


def _at(moment: datetime) -> Callable[[], datetime]:
    return lambda: moment


SEEN: list[int] = []  #: the client at the door each time the run gave a fake its door


def _seen(door: paper.Door) -> dict[str, str]:
    SEEN.append(door.client)
    return {}  # falsy: a fake that answers `_seen(door) or answer` notes its door and answers


def _never(_talk: object) -> None:
    raise AssertionError("the Gateway was dialled")


def test_the_command_records_each_real_result_beside_the_pretend_brokers_once(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _world(monkeypatch)
    monkeypatch.setattr(
        conformance, "reasons", lambda door: _seen(door) | {k: v for k, v in WHY.items() if k != NO}
    )
    assert _run(tmp_path, MON, "london") == 0
    record = tmp_path / "conformance" / "trades-london-20261116-1005.csv"
    assert f"9 of 9 steps done on ISF, each recorded beside the pretend broker's in {record}." in (
        capsys.readouterr().out
    )
    with record.open(newline="", encoding="utf-8") as kept:
        head, *rows = csv.reader(kept)
    assert head == list(conformance.HEAD)
    words = _pretend(_plan(monkeypatch).second.quantity)
    assert [row[1:4] for row in rows[:-1]] == [[step, said, said] for step, said in words.items()]
    assert rows[-1] == [MON.isoformat(), "the run", "whole", "", ""]
    assert [row[4] for row in rows[:2]] == [  # nothing was sent to refuse; a reason is never empty
        "",
        f"{ID.format(1)}: {conformance.GIVEN}",
    ]
    assert set(SEEN) == {223}  # its own client
    assert book.switch(record.parent)[-1][:2] == (MON, book.Switch.DRILLED)  # the day's own drill
    monkeypatch.setattr(paper, "dial", _never)  # nothing asked when nothing is to be done
    assert _run(tmp_path, MON, "us") == 0  # New York is shut at 10:05
    assert _run(tmp_path, MON.replace(hour=16, minute=30), "london") == 0  # the closing auction
    for near in ((14, 26), (14, 40)):  # within ten minutes of a desk round, and in one
        assert _run(tmp_path, MON.replace(hour=near[0], minute=near[1]), "london") == 0
    assert _run(tmp_path, MON.replace(hour=14, minute=45), "us") == 0
    said = capsys.readouterr().out.splitlines()
    assert ["New York is shut" in said[0], "London is shut" in said[1]] == [True, True]
    assert ["a desk round runs" in line for line in said[2:]] == [True] * 3
    with pytest.raises(SystemExit, match="--conformance london"):
        _run(tmp_path, MON, "paris")


def test_each_markets_run_talks_to_the_gateway_under_its_own_client_id(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _world(monkeypatch)
    both = MON.replace(hour=15, minute=35)  #: London and New York both trade
    seen = {}
    for market in ("london", "us"):
        SEEN.clear()
        with suppress(ValueError):  #: the fixture lists no plain US line: the door was seen by then
            _run(tmp_path, both, market)
        seen[market] = set(SEEN)
    SEEN.clear()
    assert seen == {"london": {223}, "us": {232}}
    assert {*conformance.CLIENTS.values()}.isdisjoint(
        {paper.DESK, paper.ZOO_CLIENT, history.CLIENT, live.CLIENT, live.MINUTE_CLIENT}
        | {live.STREAM_CLIENT, *live.POLLED_CLIENTS.values()}
    )


def test_a_run_that_failed_is_code_1_and_recorded_and_the_next_run_tries_again_beside_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _world(monkeypatch, sells=False)
    assert _run(tmp_path, MON, "london") == 1
    assert "8 of 9 steps done on ISF" in (said := capsys.readouterr().out)
    assert "A later day tries again; the account left as found." in said
    root = tmp_path / "conformance"
    with (root / "failed-london-20261116-1005.csv").open(newline="", encoding="utf-8") as kept:
        assert list(csv.reader(kept))[-1][1:3] == ["the run", "FAILED, at: the stop triggered"]
    assert (root / "ended-london-20261116-1005.csv").exists()  # the desk's check is told it ended
    _run(tmp_path, MON + timedelta(minutes=30), "london")  # the loop's next: a record of its own
    assert len(list(root.glob("failed-london-*"))) == 2


def test_beside_a_desk_holding_it_trades_another_line_ends_flat_and_names_a_holding_moved(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # the desk has an order on ISF, the line that traded most, then holds it: the run is on EQQQ
    broker = _world(monkeypatch)
    monkeypatch.setattr(paper, "whole", _desk(holds=False))  # an order working, nothing held
    assert _run(tmp_path, MON, "london") == 0
    assert "on EQQQ" in capsys.readouterr().out
    assert {i[9:] for i in broker.submitted()} == {
        "conf1lse1005-EQQQ",
        "conf2lse1005-EQQQ",
        "conf3lse1005-EQQQ",
        "zoo_conf4lse1005-EQQQ",
        "zoo_conf5lse1005-EQQQ",
    }
    assert (broker.holdings(), book.positions(tmp_path / "conformance")) == ((), {})
    monkeypatch.setattr(paper, "whole", _desk(moves=True, stops=False))  # held; moved at the end
    assert _run(tmp_path, MON + timedelta(minutes=30), "london") == 1
    assert "on EQQQ" in (said := capsys.readouterr().out)  # held, though no order of the desk's
    assert "FIRST-LIGHT FAULT: the desk's holdings changed: ISF STK GBP 5 -> 0." in said


def test_a_conformance_run_with_no_price_of_today_fails_naming_its_lines(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """O380, 8 Dec; 11 Dec 09:08 a green 'nothing done' all day. No line priced today fails."""
    _world(monkeypatch)
    monkeypatch.setattr(bars, "five", lambda *_: ())
    assert _run(tmp_path, MON, "london") == 1
    said = capsys.readouterr().out
    assert "nothing done, no line has a price of today" in said and "EQQQ" in said and "ISF" in said
    assert not list(tmp_path.rglob("trades-*"))  #: no order sent, no record begun
    assert _run(tmp_path, MON.replace(hour=2), "london") == 0  #: the venue shut: a pass
    assert "nothing done" in capsys.readouterr().out


def test_a_holding_of_the_runs_own_is_read_as_its_own_and_one_both_hold_is_named(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _world(monkeypatch)
    apart: list[frozenset[str]] = []

    def seen(_root: Path, now: datetime, door: paper.Door) -> clearance.Check:
        apart.append(door.apart.holdings if door.apart else frozenset())
        return clearance.Check(now, ())

    monkeypatch.setattr(clearance, "check", seen)
    real = book.positions

    def positions(root: Path, *upto: date) -> dict[str, int]:
        return {"ISF": 5} if root == tmp_path / "conformance" else real(root, *upto)

    monkeypatch.setattr(book, "positions", positions)  # an earlier run's buy, in its own book
    for shares, said in ((5, "an earlier run's own 5 still held"), (7, "the run's own meet")):
        held = paper.Account((paper.Holding("DU1", "ISF", "STK", "GBP", Decimal(shares)),), ())
        monkeypatch.setattr(paper, "whole", lambda _door=None, held=held: held)
        assert _run(tmp_path, MON, "london") == 1
        out = capsys.readouterr().out
        assert said in out and "the broker holds 0" not in out
    # its own holding is never put apart: by any check, before settle, after it, or in the run
    assert apart and set(apart) == {frozenset()}


def test_an_own_book_share_the_broker_sold_is_settled_from_its_fills_and_the_run_begins(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    broker = _world(monkeypatch)
    buy = Fill("e1", ID.format(3), "ISF", 1, Decimal(110), FRI)
    sale = Fill("e2", ID.format(3) + "-stop", "ISF", -1, Decimal(99), FRI)
    book._record(tmp_path / "conformance", [buy])  # its own book: one share, the sale unread

    class Told:  # the broker's own fills of the day tell of the sale
        def __getattr__(self, name: str) -> object:
            return getattr(broker, name)

        def fills(self) -> tuple[Fill, ...]:
            return (buy, sale)

    monkeypatch.setattr(placing, "Paper", lambda _list, _root, _clock, door: _seen(door) or Told())
    _run(tmp_path, MON, "london")
    assert "NOT BEGUN" not in capsys.readouterr().out
    rows = "".join(
        x.read_text(encoding="utf-8") for x in (tmp_path / "conformance").glob("*-london-*")
    )
    assert f"ISF settled from the broker's fills: {sale.order_id} -1" in rows


@pytest.mark.parametrize("out", ["115.50", "95"])  #: the stop put above the market, and its fall
def test_a_part_fill_at_the_broker_is_the_same_step_at_the_pretend(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, out: str
) -> None:
    """IDTL, 8 Dec 10:15: the real buy filled 1,292 of 20,004 before the desk withdrew the rest;
    IB1T's stop, 13:16, sold 50 of 12,828 in 30 s. The pretend is given each real fill, as it is
    the real stop's price, and fills that many: both sides name the same shares at each step."""
    run, steps = _plan(monkeypatch), list(PRETEND)
    run = replace(run, second=replace(run.second, quantity=100))  #: a tape of the days it was big
    monkeypatch.setattr(conformance, "reasons", lambda _door: {})
    beside = conformance.pretend(run)
    _, differ, note = conformance._noted(
        tmp_path, tmp_path / "r.csv", run, beside, _at(MON), paper.Door(0)
    )
    buy, stop, back, wanted = (
        ID.format(3),
        f"{ID.format(3)}-stop",
        ID.format(9),
        run.second.quantity,
    )
    real = {  # the real side's words, its fills planted in the run's book as the broker gave them
        steps[6]: (buy, 12, "110", f"12 of {wanted} shares done ({buy}: the rest withdrawn)"),
        steps[7]: (stop, -5, out, conformance.STILL.format(stop, conformance.WAITS)),
        steps[8]: (back, -7, "110", f"{back}: 7 of 7 shares done"),
    }
    for n, step in enumerate(steps):
        if step not in real:
            note(step, beside[step])
            continue
        order_id, shares, price, said = real[step]
        book._record(
            tmp_path, [Fill(f"{n:04}", order_id, "ISF", shares, Decimal(price), MON.date())]
        )
        note(step, f"{said}; fills: {order_id} {shares:+} at {price}; held: whatever")
        assert f"{order_id} {shares:+} at " in beside[step]
    assert differ == []


def test_a_run_with_a_step_not_tried_reads_part_by_name_never_whole(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """London 14 Dec 08:35, 08:52: two buys went unfilled, the sale and the moved stop were not
    tried, yet the line said '9 of 9 steps done' and the record 'whole'."""
    broker = _world(monkeypatch)
    monkeypatch.setattr(conformance, "reasons", lambda _door: {})
    run, place = _plan(monkeypatch), broker.place

    def unfilled(order: Order | Sale) -> Report:
        if order.order_id != run.first.order_id:
            return place(order)
        return Report(order.order_id, (), f"{order.order_id}: Cancelled by Trader")

    monkeypatch.setattr(broker, "place", unfilled)
    assert _run(tmp_path, MON, "london") == 0  #: the broker's answer, never a failure
    said = capsys.readouterr().out
    record = tmp_path / "conformance" / "failed-london-20261116-1005.csv"
    with record.open(newline="", encoding="utf-8") as kept:
        rows = list(csv.reader(kept))
    buy = next(row[1] for row in rows if row[2].startswith(parts.NO_FILL))
    tried = [row[1] for row in rows if row[2].startswith(parts.NO_FILL_UNTRIED)]
    assert "7 of 9 steps done" in said and "9 of 9" not in said
    assert f"unfilled buys: {buy}; steps not tried: {'; '.join(tried)}" in said
    assert rows[-1][2].startswith("PART") and rows[-1][2] != "whole"
    was, whole = conformance_tape.Streak(2, None, None), said.replace(" PART,", "")
    assert conformance_tape._after(was, "london", MON, said).clean == 2  #: neither clean nor fault
    assert conformance_tape._after(was, "london", MON, whole).clean == 3


def test_a_market_buy_the_broker_leaves_unfilled_is_a_named_no_fill_and_its_sale_is_not_tried(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """IDTL, 9 Dec: the real buy was left unfilled and withdrawn; the sale then ran on a book
    holding 0. Both sides name the step 'no fill', the sale 'not tried', no difference."""
    run, steps = _plan(monkeypatch), list(PRETEND)
    monkeypatch.setattr(conformance, "reasons", lambda _door: {})
    first, sale = steps[1], steps[3]

    class Unfilled(Pretend):
        def place(self, order: Order | Sale) -> Report:
            if order.order_id != run.first.order_id:
                return super().place(order)
            return Report(order.order_id, (), f"{order.order_id}: Cancelled by Trader")

    broker, real = Unfilled({}, {}), dict[str, str]()
    broker.open(run.today)
    side = conformance.Side(tmp_path, broker, lambda: (), lambda _: None)
    _, differ, note = conformance._noted(
        tmp_path, tmp_path / "r.csv", run, conformance.pretend(run), _at(MON), paper.Door(0)
    )

    def both(step: str, said: str) -> None:
        real[step] = said
        note(step, said)

    live = parts.live(side, run, both)
    assert real[first].startswith("no fill: ") and real[sale] == parts.NO_FILL_UNTRIED
    assert differ == [] and "no fill" not in live
    note(
        steps[3], "sent; fills: Q-9 +5 at 1; held: whatever"
    )  #: a later divergence is still a difference
    assert differ == [steps[3]]
    sent = conformance.pretend(run, unfilled=frozenset({first}))
    assert sent[first].startswith("no fill; ") and sent[sale] == parts.NO_FILL_UNTRIED


@pytest.mark.parametrize("n", [1, 2, 3, 4, 5, 6, 7, 8])
def test_a_broker_silent_at_any_question_is_named_by_it_and_no_share_is_left_bare_unsaid(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, n: int
) -> None:
    """14 Dec 10:04: the broker fell silent before the last sale; the shares stood five minutes
    under no stop and the fault named only the inside of the program. Silent at each question in
    turn (1-3, 5: the buys and the sale's orders; 4 the moved stop; 6 the stop made to sell), the
    step says which question and the line; silent at the last sale (7), its shares are said to
    stand under no stop, with how many."""
    run, said = _plan(monkeypatch), dict[str, str]()
    broker, steps = _market(run, ISF), list(PRETEND)
    silent, place = ID.format(9), broker.place

    def mute(*_: object) -> None:
        raise TimeoutError("waited 30 s at each step")

    def quiet(order: Order | Sale) -> Report:
        if order.order_id == silent:
            mute()
        return place(order)

    def none(_: Order) -> None:
        return None

    monkeypatch.setattr(broker, "place", quiet)
    if n == 2:
        monkeypatch.setattr(broker, "cancel_stop", mute)
    if n == 5:
        monkeypatch.setattr(broker, "restop", mute)
    silent = {1: ID.format(1), 3: ID.format(2), 4: ZOO.format(4), 6: ID.format(3)}.get(n, silent)
    fall: parts.Fall = mute if n == 7 else none
    conformance.live(conformance.Side(tmp_path, broker, lambda: (), fall), run, said.__setitem__)
    assert said[steps[n]].endswith(parts.SILENCE_AT.format(steps[n], "ISF"))
    if n == 8:
        shares = book.positions(tmp_path)["ISF"]
        assert f"shares {parts.BARE}: ISF {shares}" in said[steps[8]]


def test_the_seed_draws_the_order_of_the_steps_and_no_order_leaves_a_share_bare(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _store(monkeypatch, _fetch)
    lines = ([EQQQ, ISF], SPY, MON.date(), FX, STAMP, HOME)
    drew = {s: conformance.plan(*lines, seed=s) for s in range(12)}
    assert drew[3] == conformance.plan(*lines, seed=3) and drew[3].draw != parts.DEFAULT_DRAW
    assert len({r.draw for r in drew.values()}) > 3 and {r.moves for r in drew.values()} == {1, 2}
    for run in drew.values():
        steps = [n for n, _ in parts._steps(run)]
        said, at = conformance.pretend(run), steps.index
        assert not [n for n, v in said.items() if v.startswith(conformance.FAILED)]
        assert said[steps[-1]].endswith("held: none; stops: none")  # left as found
        assert at(parts.FIRST) < at(parts.SALE) and at(parts.ZOO) < at(parts.MOVED)
        assert at(parts.BOUGHT) + 1 == at(parts.TRIGGER) == len(steps) - 2
        assert f"stop moved {run.moves}x" in parts.drawn(run, 1) and steps[0] in parts.drawn(run, 1)


def test_a_limit_that_cannot_fill_is_cancelled_and_seen_gone(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _store(monkeypatch, _fetch)
    lines = ([EQQQ, ISF], SPY, MON.date(), FX, STAMP, HOME)
    drew = [conformance.plan(*lines, seed=s) for s in range(12)]
    limited = [r for r in drew if r.rest is not None]
    assert limited and len(limited) < len(drew)  # some seeds send it, not all
    for run in limited:
        rest = run.rest
        assert rest is not None and rest.quantity == 1 and rest.limit == (rest.market or 0) / 2
        said = conformance.pretend(run)
        assert "cancelled and seen gone" in said[parts.UNFILLED_LIMIT]
        assert said[parts._steps(run)[-1][0]].endswith("held: none; stops: none")
        assert not [n for n, v in said.items() if v.startswith(conformance.FAILED)]
    run = limited[0]
    assert run.rest is not None
    broker = _market(run, run.rest.line)
    broker.place(run.rest)  # left resting at the end of a run
    assert broker.working() == (run.rest.order_id,)
    with pytest.raises(ValueError, match="left resting"):
        parts._leave(conformance.Side(tmp_path, broker, lambda: (), lambda _: None), run)


def test_a_limit_the_broker_itself_ended_unfilled_is_seen_gone_though_the_desks_cancel_names_nothing(  # noqa: E501 the card names this check
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _store(monkeypatch, _fetch)
    lines = ([EQQQ, ISF], SPY, MON.date(), FX, STAMP, HOME)
    run = next(r for r in (conformance.plan(*lines, seed=s) for s in range(12)) if r.rest)
    rest = run.rest
    assert rest is not None
    ref = rest.order_id
    ended = (
        f"{ref}: 0 of 1 shares done ({ref}: the broker says Cancelled, "
        "0 shares filled and 1 not; its fills today come to 0 shares)"
    )
    working = f"{ref}: 0 of 1 shares done ({ref}: working, none filled yet)"

    class Quiet:
        def cancel(self) -> tuple[str, ...]:
            return ()

    side = conformance.Side(tmp_path, Quiet(), lambda: (), lambda _: None)  # type: ignore[arg-type]
    monkeypatch.setattr(parts, "_send", lambda _side, _order: ended)
    assert parts._limit(side, run).endswith("cancelled and seen gone")
    monkeypatch.setattr(parts, "_send", lambda _side, _order: working)
    with pytest.raises(ValueError, match="its cancel named"):
        parts._limit(side, run)
    part = ended.replace("0 shares filled and 1", "1 shares filled and 0")
    monkeypatch.setattr(parts, "_send", lambda _side, _order: part)
    with pytest.raises(ValueError, match="its cancel named"):
        parts._limit(side, run)


def test_an_account_read_that_gets_no_end_keeps_what_the_broker_did_send_with_its_times(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """14 Dec 09:30: a read of 30 s with no end left nothing to say which part was missing; now a
    broker that sends its holdings and stops leaves them, each with its time, beside the record."""
    _world(monkeypatch)
    held, sent, tp = [*test_paper.HELD], list[bytes](), test_paper
    wire = tp._wire(tp.HELLO, tp.ACCOUNTS, tp.NEXT, held, tp.ENDS[0]).getvalue()
    monkeypatch.setattr(paper, "dial", lambda talk, _w=0: talk(tp._Silent(wire), sent.append))
    with pytest.raises(TimeoutError):
        _run(tmp_path, MON, "london")
    (kept,) = (tmp_path / "conformance").glob("silence-london-*.txt")
    said = [line.split(" ", 1) for line in kept.read_text().splitlines()]
    assert [m for _, m in said][-2:] == ["|".join(held), "62|1"] and ":" in said[0][0]
    assert sum(b"61" + bytes([0]) in x for x in sent) == 1  # one ask, never two


def test_a_restart_at_any_step_and_a_repeated_send_leave_one_share_and_its_stop(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Two lines held at once (EQQQ and ISF, each its own run), a restart (a fresh Side on the
    same book and broker) after every step, and every buy sent twice: the second send buys
    nothing, and after each step each share held has its stop."""
    _store(monkeypatch, _fetch)
    lines = enumerate((EQQQ, ISF))
    runs = [conformance.plan([x], SPY, MON.date(), FX, f"100{n}", HOME) for n, x in lines]
    broker = _market(runs[0], EQQQ, ISF)
    #: the desk-size buy of the second line is the open-risk gate's to refuse beside the first's
    chains = [
        [(n, a, r) for n, a in parts._steps(r)[:-1] if r is runs[0] or n != parts.BOUGHT]
        for r in runs
    ]
    for name, act, run in (s for pair in zip_longest(*chains) for s in pair if s):
        side = conformance.Side(tmp_path, broker, lambda: (), lambda _o: None)  # a restart
        act(side)
        held = dict(broker.holdings())
        again = {parts.FIRST: run.first, parts.ZOO: run.zoo, parts.BOUGHT: run.second}.get(name)
        if again:
            parts._send(side, again)  # the same order again
        assert dict(broker.holdings()) == held
        assert {n for n, s in held.items() if s} <= {n for n, _ in broker.stops()}


def test_another_clients_stop_on_a_line_of_the_other_market_is_named_and_does_not_bar_this_markets_run(  # noqa: E501 - the box names its check by this name
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    stop = "{}: an order resting at the broker to SELL 486 (STP, P, client 9): not the desk's own"
    _world(monkeypatch, found=(stop.format("SPY"),))
    assert _run(tmp_path, MON, "london") == 0
    assert "Left, on the other market's lines: SPY: an order resting" in capsys.readouterr().out
    _world(monkeypatch, found=(stop.format("ISF"),))
    assert _run(tmp_path, MON + timedelta(minutes=30), "london") == 1
    assert "NOT BEGUN, nothing sent: the paper account is not quiet: ISF" in capsys.readouterr().out


def test_a_stop_step_after_a_withdrawn_sale_leaves_the_earlier_shares_stop_resting(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """17 Dec: only the run's own stop goes to settle, never a withdrawn sale's share's."""
    listed, run = LISTED["ISF"], _plan(monkeypatch)
    n, name = run.second.quantity, f"{ID.format(3)}-stop"
    paid = Fill("0001", ID.format(3), "ISF", n, Decimal("110.004"), MON.date())
    book._record(tmp_path, [paid])
    earlier, mine = SimpleNamespace(ref="earlier-stop"), SimpleNamespace(ref=name)
    monkeypatch.setattr(paper, "read", lambda _door: None)
    monkeypatch.setattr(placing, "on", lambda *_: (Decimal(n + 1), [earlier, mine]))
    monkeypatch.setattr(placing.Paper, "fills", lambda _: (paid,))
    settled = list[tuple[object, ...]]()
    monkeypatch.setattr(placing.Paper, "settle", lambda _, *asked: settled.append(asked))
    door = paper.Door(conformance.CLIENT)
    adapter = placing.Paper(LISTED, tmp_path, lambda: MON, door)
    assert isinstance(listed, Listing)
    conformance._raised(adapter, tmp_path, listed, lambda _s: None, door)(run.second)
    assert [stops for _, _, stops, _ in settled] == [[mine], [mine]]


def test_no_run_draws_a_line_of_the_plain_holding(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Offered VUAG, SGLN, CMOD, IDTL and ISF, none held, the run's plan is given ISF alone."""
    from desk.lines import TRADED

    _world(monkeypatch)
    offered = {
        s: Listing(next(x for x in TRADED if x.symbol == s), str(n), "LSEETF", 1, CENT)
        for n, s in enumerate(("VUAG", "SGLN", "CMOD", "IDTL", "ISF"), 20)
    }
    monkeypatch.setattr(listing, "read", lambda _lines, _door: offered)
    monkeypatch.setattr(paper, "whole", _desk(holds=False, stops=False))
    drawn: list[str] = []

    def plan(lines: list[Line], *_rest: object) -> None:
        drawn.extend(line.symbol for line in lines)
        raise LookupError("the draw is all this test looks at")

    monkeypatch.setattr(conformance, "plan", plan)
    with suppress(LookupError):
        _run(tmp_path, MON, "london")
    assert drawn == ["ISF"], "the holding's four lines are never the run's to trade"
