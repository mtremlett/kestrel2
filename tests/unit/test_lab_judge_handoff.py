"""The judged strategies' tickets handed to the desk, and the first paper order they end in."""

from __future__ import annotations

import json
import sqlite3
import statistics
from collections.abc import Sequence
from contextlib import closing
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from itertools import pairwise
from pathlib import Path
from typing import Any

import pytest
from last_year import answered
from test_lab_judge_fresh import MONDAY
from test_lab_judge_fresh import home as store  # noqa: F401 - the fixture, by this name
from test_lab_judge_trial import AFTER, BLEND, _answer, _count, _door

from desk import bars, book, day, halt, strategy, tickets, venues
from desk.broker import Pretend
from desk.command import PREFLIGHTS, ROOT
from desk.grimes import GRIMES
from desk.lines import LINES, TAG, Line
from desk.orders import Settings
from desk.store import Bar
from lab import (
    card_board,
    history_bars,
    judge_backtest,
    judge_board,
    judge_book,
    judge_catalogue,
    judge_counted,
    judge_facts,
    judge_fresh,
    judge_handoff,
    judge_results,
    judge_rung_command,
    judge_ticket,
    judge_top,
    judge_trial,
    kill_board,
)
from lab.judge_final import Verdict
from lab.judge_holdings import AT_MONTH_ENDS_TAIL

DAY = _door(judge_board.funds()[0])[-1].day  #: the planted funds' last close


INDEX = [0.01, -0.02, 0.015, -0.005, 0.02, -0.01, 0.005, -0.015]
OWN = [0.01, 0.01, -0.01, 0.02, -0.02, 0.0, 0.01, -0.01]
RECORD = kill_board.Record(
    [10_000, 12_000, 9_000, 13_000],
    [0.001, 0.003],
    3.0,
    [i / 2 + o for i, o in zip(INDEX, OWN, strict=True)],
    INDEX,
)


def _moving(bars: Sequence[Bar], at: date) -> list[Bar]:
    """The bars a hundredth of a per cent up and back on alternate sessions before the session
    before `at`, so no fund stands still for twenty sessions (RB-1270); that session and `at` are
    left exact, so a jump on `at` reads as the jump it is told to be."""
    before = [bar.day for bar in bars if bar.day < at]
    last = before[-1] if before else at
    return [
        replace(bar, close=bar.close * Decimal("1.0001")) if bar.day < last and k % 2 else bar
        for k, bar in enumerate(bars)
    ]


def _keep(folder: Path, name: str, on: date) -> None:
    """Keep the strategy's four death lines, written on `on`, as the only ones in the folder."""
    (folder / kill_board.DEATH_LINES_FILE).unlink(missing_ok=True)
    file = kill_board.death_file(name, RECORD, on)
    kill_board.keep(folder, name, kill_board.Board(file.fall, file.cost, file.turnover, file.index))


@pytest.fixture
def home(tmp_path: Path) -> Path:
    _count(tmp_path)
    (tmp_path / ROOT).mkdir()
    _keep(tmp_path / ROOT, BLEND, DAY - timedelta(days=1))
    rates = {"GBP": Decimal(1), "USD": Decimal("0.8")}
    book.record_rates(tmp_path / ROOT, DAY, rates)
    return tmp_path


def test_the_desk_reads_the_boards_own_answers_file() -> None:
    assert judge_results.RESULTS == tickets.BOARD_KEPT


@pytest.mark.parametrize(
    ("verdict", "refused", "luck", "tier"),
    [
        (Verdict.PASSED, (), 5.0, "passed"),
        (Verdict.PAPER_TRIAL, ("luck",), 3.2, "paper trial"),
        (Verdict.PAPER_TRIAL, ("walk",), 4.5, "paper trial"),
        (Verdict.REFUSED, ("costs",), 4.5, None),
        (Verdict.UNPROVEN, (), 4.5, None),
    ],
)
def test_only_a_pass_or_a_paper_trial_is_handed_over_with_its_london_twins(
    home: Path, verdict: Verdict, refused: tuple[str, ...], luck: float, tier: str | None
) -> None:
    """An older pass beneath a newer answer hands nothing over; nor does a rule never judged."""
    _answer(home, Verdict.PASSED)
    _answer(home, verdict, refused, luck)
    if tier == "passed":
        answered(home, BLEND)
    assert judge_handoff.main(home, _door, AFTER) == 0
    given = tickets.handed(home / ROOT)
    assert given.day == DAY
    want = [(BLEND, tier, ("VUSA", "XMWX"))] if tier else []
    assert [(t.strategy, t.tier, t.symbols) for t in given.tickets] == want
    label = "" if tier == "passed" else "; last year not seen"
    label += judge_facts.SOAK_SAID  #: it has no facts of its own written down (O891)
    assert all(t.judged == "judged in dollars only" + label for t in given.tickets)
    assert all(given.newest[t.strategy] == t.answer for t in given.tickets)


def test_a_file_made_with_no_count_for_the_ladders_mark_keeps_every_ticket_and_buys_nothing(
    home: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A pass handed over, then the ladder's mark moved with no count kept for it: the next file
    carries the same ticket, buys nothing, and both it and the report name the missing count."""
    _answer(home, Verdict.PASSED)
    answered(home, BLEND)
    assert judge_handoff.main(home, _door, AFTER) == 0
    root = home / ROOT
    before = [(t.strategy, t.tier, t.symbols) for t in tickets.handed(root).tickets]
    assert before == [(BLEND, "passed", ("VUSA", "XMWX"))]
    capsys.readouterr()
    monkeypatch.setattr(judge_counted, "mark", lambda: "a ladder never counted")
    assert judge_handoff.main(home, _door, AFTER) == 0
    after = tickets.handed(root)
    assert [(t.strategy, t.tier, t.symbols) for t in after.tickets] == before
    assert "not counted" in after.no_buys
    assert "not counted" in capsys.readouterr().out


def test_a_card_the_desk_cannot_trade_gets_no_ticket_and_stops_no_other_strategys(
    home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Gold at Christmas buys at the close it is decided on: no round of the desk's can."""
    _answer(home, Verdict.PAPER_TRIAL, ("luck",), 3.2)
    judge_handoff.hand(home, _door, AFTER)
    alone = tickets.handed(home / ROOT)
    given = judge_trial.on_trial(home)
    monkeypatch.setattr(judge_trial, "on_trial", lambda _: ("g2715", *given))
    (home / ROOT / tickets.TICKETS_ON).unlink()  #: so the file read next is the second one's own
    judge_handoff.hand(home, _door, AFTER)
    assert tickets.handed(home / ROOT) == alone and alone.tickets and not alone.no_buys


def test_prices_that_end_on_different_days_leave_the_file_as_it_was(
    home: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _answer(home, Verdict.PASSED)
    judge_handoff.hand(home, _door, AFTER)
    before = (home / ROOT / tickets.TICKETS_ON).read_bytes()

    def behind(line: Line) -> list[Bar]:
        bars = list(_door(line))
        return bars[:-1] if line.symbol.startswith("EFA-") else bars

    assert judge_handoff.main(home, behind, AFTER) == 1
    assert "refused: no tickets handed over" in capsys.readouterr().out
    assert (home / ROOT / tickets.TICKETS_ON).read_bytes() == before
    assert not list((home / ROOT).glob("*.tmp"))


def test_a_stale_store_and_a_locked_one_hand_nothing_over_by_name_and_the_next_run_does(
    store: Path,  # noqa: F811 - the fixture above
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The night's refresh not ended: Monday's bar not yet there, then the store held by its
    writer. Read as it stood, the board's own frozen prices are refused too."""
    monkeypatch.setattr(bars, "WAIT", 0.05)
    root = store / ROOT
    book.record_rates(root, date(2026, 12, 18), {"GBP": Decimal(1), "USD": Decimal("0.8")})

    def run(now: datetime, frozen: bool = False) -> tuple[int, str]:
        door = history_bars.reader(store) if frozen else judge_fresh.reader(store, now)
        return judge_handoff.main(store, door, now), capsys.readouterr().out

    code, said = run(datetime(2026, 12, 22, 2, tzinfo=UTC))
    assert code == 1
    assert "refused: no tickets handed over: VTI's prices end on 2026-12-18" in said
    code, said = run(MONDAY, frozen=True)
    assert code == 1
    assert "VTI's prices end on 2026-11-13" in said
    file = bars.files(store / bars.LIVE)[bars.DAILY]
    with closing(sqlite3.connect(file, isolation_level=None)) as other:
        other.execute("PRAGMA locking_mode = EXCLUSIVE")
        other.execute("BEGIN EXCLUSIVE")
        code, said = run(MONDAY)
        assert code == 1
        assert "VTI's prices cannot be read now" in said
        assert "locked" in said
        assert not (root / tickets.TICKETS_ON).exists()
        other.execute("ROLLBACK")
    assert run(MONDAY)[0] == 0
    assert tickets.handed(root).day == date(2026, 12, 18)


def _until(last: date, falls: date) -> judge_fresh.Door:
    """The planted funds held to `last`, US shares fallen by a third from the day `falls`."""

    def door(line: Line) -> Sequence[Bar]:
        read = list(_door(line))
        for on in venues.sessions("US", DAY + timedelta(1), last):
            read.append(replace(read[-1], day=on))
        if line.symbol.removesuffix(TAG) != judge_board.funds()[0].symbol:
            return read
        return [replace(b, close=b.close * 2 / 3) if b.day >= falls else b for b in read]

    return door


def test_a_halt_of_several_sessions_never_delays_a_sale(
    home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RB-387: a halt stops buys, never exits. Bought on Monday, halted that night: each night's
    file is still written, the share is kept while its strategy holds the line and sold in the
    session after it leaves, and no line is bought."""
    monkeypatch.setattr(strategy, "STRATEGIES", {})
    _answer(home, Verdict.PASSED)
    root, falls = home / ROOT, date(2026, 10, 28)
    days = venues.sessions("LSE", DAY, date(2026, 10, 30))
    vusa = next(x for x in LINES if x.symbol == "VUSA")
    held = [Bar(d, *(Decimal(50),) * 4, 10**7) for d in days]
    broker, rates = Pretend({vusa: held}, {}), {"GBP": Decimal(1), "USD": Decimal("0.8")}
    done = dict[date, list[tuple[str, int]]]()
    for before, on in pairwise(days):
        night = datetime(on.year, on.month, on.day, 3, tzinfo=UTC)
        assert judge_handoff.main(home, _until(before, falls), night) == 0
        given = tickets.handed(root)
        assert (given.day, given.no_buys != "") == (before, on > days[1])
        broker.open(on)
        with (root / PREFLIGHTS).open("a", encoding="utf-8") as out:
            out.write(f"PREFLIGHT {on:%a %d %b}: READY. all.\n")
        saved = {vusa: [b for b in held if b.day < on]}
        room = Settings(Decimal(234_000))
        sent = day.trade(root, saved, broker, room, on, rates, handed=given)
        done[on] = [(s.order_id, s.filled) for s in sent if s.filled]
        if on == days[1]:
            halt.call(root, night, "stopped")
    bought, sold = (f"{d:%Y%m%d}-inc_board trend blend-VUSA" for d in (days[0], falls))
    want: dict[date, list[tuple[str, int]]] = {on: [] for on in days[1:]} | {
        days[1]: [(bought, 1)],
        days[4]: [(sold, 1)],
    }
    assert done == want
    assert broker.holdings() == broker.stops() == ()
    assert len(halt.in_force(root)) == 1


def test_a_jump_nobody_checked_stops_the_buys_of_its_own_strategies_and_no_sale(
    home: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """RB-1061: US shares fall by a third in a night, the size of a 3 for 2 split. The file is
    written whole, the strategy that holds them named with the fund and the day, its lines there for
    the sales alone; put on the desk's record it buys again. The same fall in a fund it never held
    is nothing to it. A price a hundred times too high is no market's, and is refused by name."""
    _answer(home, Verdict.PASSED)
    root, own = home / ROOT, judge_board.funds()

    def jumped(symbol: str, times: Decimal) -> judge_fresh.Door:
        def door(line: Line) -> Sequence[Bar]:
            read = list(_door(line))
            if line.symbol.removesuffix(TAG) == symbol:
                read[-20:] = [replace(b, close=b.close * times) for b in read[-20:]]
            return read

        return door

    third, at = Decimal(2) / 3, _door(own[0])[-20]
    assert judge_handoff.main(home, jumped("VTI", third), AFTER) == 0
    assert f"{BLEND}: no ticket, VTI {at.day}: " in (said := capsys.readouterr().out)
    assert "a 3-for-2 split nobody recorded" in said and "refused" not in said
    (one,) = tickets.handed(root).tickets
    assert one.late == DAY and not (root / judge_ticket.TICKETS).exists()
    for by in ("1.5", "2.9", "0.5", "1"):  #: 1.5: the price before the fall; 1: the right one
        real = {at.day: at.close * third * Decimal(by)}
        with monkeypatch.context() as checked:
            checked.setattr(
                judge_rung_command, "confirmed", lambda f, r=real: r if f == "VTI" else {}
            )
            assert judge_handoff.main(home, jumped("VTI", third), AFTER) == 0
        assert (tickets.handed(root).tickets[0].late is None) is (by == "1"), by
    assert judge_handoff.main(home, jumped("DBC", third), AFTER) == 0
    assert tickets.handed(root).tickets[0].late is None
    capsys.readouterr()
    assert judge_handoff.main(home, jumped("DBC", Decimal(100)), AFTER) == 1
    assert f"one set of sessions: DBC {_door(own[7])[-20].day}: " in capsys.readouterr().out


def test_a_true_fall_after_the_frozen_end_in_a_fund_nobody_holds_holds_back_no_file(
    store: Path,  # noqa: F811 - the fixture above
) -> None:
    """RB-1118: past the board's frozen end a fund that nearly halved refused the whole file, sales
    too, whoever held it. A wrong unit still does."""
    root = store / ROOT
    book.record_rates(root, date(2026, 12, 18), {"GBP": Decimal(1), "USD": Decimal("0.8")})
    fresh = judge_fresh.reader(store, MONDAY)

    def fell(line: Line, by: str) -> Sequence[Bar]:
        bars, own = list(fresh(line)), line.symbol.removesuffix(TAG) == "DBC"
        return [
            *bars[:-2],
            *(replace(b, close=b.close * Decimal(by)) for b in bars[-2:] if own),
        ] + ([] if own else bars[-2:])

    assert judge_handoff.main(store, lambda line: fell(line, "0.55"), MONDAY) == 0
    assert tickets.handed(root).day == date(2026, 12, 18)
    assert judge_handoff.main(store, lambda line: fell(line, "0.01"), MONDAY) == 1


def test_a_jump_in_a_fund_only_read_holds_back_the_buys_and_the_sales_it_caused(
    store: Path,  # noqa: F811 - the fixture above
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """RB-1118: dual momentum holds US shares while they beat cash and never holds the cash fund it
    reads. SHY and its twin jump 1.7 times: cash "wins", and it would sell its shares for Treasuries
    on a price in doubt. Both wait, named, until the day is on the desk's record. A jump in a fund
    that decides nothing stops nothing, and nor does one that leaves the decision as it was."""
    name, root, fresh = "dual momentum", store / ROOT, judge_fresh.reader(store, MONDAY)
    book.record_rates(root, date(2026, 12, 18), {"GBP": Decimal(1), "USD": Decimal("0.8")})
    _answer(store, Verdict.PAPER_TRIAL, ("luck",), 3.2, name=name)
    _keep(root, name, date(2026, 12, 17))
    at = fresh(judge_board.funds()[0])[-5].day

    def night(symbol: str, by: str) -> tickets.Ticket:
        def door(line: Line) -> Sequence[Bar]:
            own, times = line.symbol.removesuffix(TAG) == symbol, Decimal(by)
            bars = _moving(fresh(line), at)
            return [replace(b, close=b.close * times) if own and b.day >= at else b for b in bars]

        assert judge_handoff.main(store, door, MONDAY) == 0
        return next(t for t in tickets.handed(root).tickets if t.strategy == name)

    shares, bonds = (judge_ticket.TWIN[fund] for fund in ("VTI", "IEF"))
    assert (night("DBC", "1.7").symbols, night("DBC", "1.7").late) == ((shares,), None)
    assert (night("SHY", "0.6").symbols, night("SHY", "0.6").late) == ((shares,), None)
    capsys.readouterr()
    doubted = night("SHY", "1.7")
    assert doubted.late == date(2026, 12, 18) and shares in doubted.symbols
    assert f"{name}: no ticket, SHY's price jumps 1.7000 times on {at}" in capsys.readouterr().out
    real = {at: Decimal(170)}
    monkeypatch.setattr(judge_rung_command, "confirmed", lambda f: real if f == "SHY" else {})
    freed = night("SHY", "1.7")
    assert (freed.symbols, freed.late) == ((bonds,), None)


def test_a_buy_left_out_under_a_halt_is_named_and_not_made_once_the_halt_is_lifted(
    home: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The file made under a halt holds no made ticket: the next night's does."""
    monkeypatch.setattr(strategy, "STRATEGIES", {})
    _answer(home, Verdict.PASSED)
    root, on = home / ROOT, venues.sessions("LSE", DAY + timedelta(1), DAY + timedelta(9))[0]
    called = halt.call(root, AFTER, "stopped")
    assert judge_handoff.main(home, _door, AFTER) == 0
    assert "no buy of these goes: a halt is in force" in capsys.readouterr().out
    assert not (root / judge_ticket.TICKETS).exists()
    halt.lift(root, called, AFTER, "over")
    vusa = next(x for x in LINES if x.symbol == "VUSA")
    held = [Bar(d, *(Decimal(50),) * 4, 10**7) for d in (DAY, on)]
    broker = Pretend({vusa: held}, {})
    broker.open(on)
    rates = {"GBP": Decimal(1), "USD": Decimal("0.8")}
    given, room = tickets.handed(root), Settings(Decimal(234_000))
    (one,) = day.trade(root, {vusa: held[:1]}, broker, room, on, rates, handed=given)
    assert one.filled == 0
    assert "a halt is in force" in str(one.reason)
    assert broker.submitted() == ()
    named = [b.order_id for listed in halt.morning(root, on).values() for b in listed]
    assert one.order_id in named


def test_a_machinery_test_is_left_out_and_stops_no_other_strategys_ticket(home: Path) -> None:
    """One of Grimes's rules is never judged evidence (`judge_catalogue.machinery_test`), so it has
    no ticket whatever answer is kept."""
    name = next(iter(GRIMES))
    assert judge_catalogue.machinery_test(name)
    _answer(home, Verdict.PASSED, name=name)
    _answer(home, Verdict.PASSED)
    for halted in (False, True):
        if halted:
            halt.call(home / ROOT, AFTER, "stopped")
        judge_handoff.hand(home, _door, AFTER)
        assert [t.strategy for t in tickets.handed(home / ROOT).tickets] == [BLEND]


def test_one_of_the_weathers_best_five_is_handed_over_after_the_passes(
    home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _answer(home, Verdict.PASSED)
    _answer(home, Verdict.REFUSED, ("luck",), 2.0, name="dual momentum")
    answered(home, BLEND)
    file = kill_board.death_file("dual momentum", RECORD, DAY - timedelta(days=1))
    kill_board.keep(
        home / ROOT,
        file.strategy,
        kill_board.Board(file.fall, file.cost, file.turnover, file.index),
    )
    monkeypatch.setattr(judge_top, "on_trial", lambda *_: (BLEND, "dual momentum"))
    judge_handoff.hand(home, _door, AFTER)
    got = [(t.strategy, t.tier) for t in tickets.handed(home / ROOT).tickets]
    assert got == [(BLEND, "passed"), ("dual momentum", "top five")]


def test_a_share_bought_on_a_ticket_is_sold_once_the_board_refuses_its_strategy(
    home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A kept pass, handed over, is one share of its London fund next session; its answer turned
    and handed over again, the share is sold and the trade's costs are on the book."""
    monkeypatch.setattr(strategy, "STRATEGIES", {})
    _answer(home, Verdict.PASSED)
    judge_handoff.hand(home, _door, AFTER)
    root = home / ROOT
    on, after = venues.sessions("LSE", DAY + timedelta(1), DAY + timedelta(9))[:2]
    vusa, fifty = next(x for x in LINES if x.symbol == "VUSA"), Decimal(50)
    held = [Bar(d, fifty, fifty, fifty, fifty, 10**7) for d in (DAY, on, after)]
    broker, room = Pretend({vusa: held}, {}), Settings(Decimal(234_000))

    def round_(at: date) -> list[tuple[str, int]]:
        broker.open(at)
        with (root / PREFLIGHTS).open("a", encoding="utf-8") as out:
            out.write(f"PREFLIGHT {at:%a %d %b}: READY. all.\n")
        saved = {vusa: [b for b in held if b.day < at]}
        handed, rates = tickets.handed(root), {"GBP": Decimal(1), "USD": Decimal("0.8")}
        sent = day.trade(root, saved, broker, room, at, rates, handed=handed)
        return [(s.order_id, s.filled) for s in sent]

    assert round_(on) == [(f"{DAY:%Y%m%d}-inc_board trend blend-VUSA", 1)]
    assert broker.holdings() == broker.stops() == (("VUSA", 1),)
    _answer(home, Verdict.REFUSED, ("survival",))
    judge_handoff.hand(home, _door, AFTER)
    assert tickets.handed(root).tickets == ()
    assert round_(after) == [(f"{on:%Y%m%d}-inc_board trend blend-VUSA", 1)]
    assert broker.holdings() == broker.stops() == ()
    (trip,) = book.round_trips(root, LINES)
    assert trip.gross == 0 and trip.costs.total > 0 and trip.profit == -trip.costs.total


def test_a_paper_trial_of_an_older_ladder_is_asked_again_and_its_new_answer_alone_makes_its_ticket(
    home: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Three paper trials kept under an older ladder's mark are each asked again, alone, through the
    board's one door: the one granted again is handed over, the one now refused is not, the one
    whose asking fails is named and stops neither; a second run asks again only that one."""
    refused, broken = "dual momentum", "ten-month average"
    for name in (BLEND, refused, broken):
        _answer(home, Verdict.PAPER_TRIAL, ("luck",), 3.2, name, ladder="an older ladder")
    asked: list[str] = []

    def ask(
        *_: object, only: str | None = None, keep: Path | None = None, **__: object
    ) -> tuple[str, ...]:
        asked.append(str(only))
        assert keep == home
        if only == broken:
            raise judge_board.Refused(f"not held: {only}")
        if only == BLEND:
            _answer(home, Verdict.PAPER_TRIAL, ("luck",), 3.2)
        else:
            _answer(home, Verdict.REFUSED, ("costs",), 4.5, refused)
        return (f"{only}: answered",)

    monkeypatch.setattr(judge_board, "command", ask)
    assert judge_trial.on_trial(home) == ()
    assert judge_handoff.main(home, _door, AFTER) == 0
    given = tickets.handed(home / ROOT)
    assert [(t.strategy, t.tier) for t in given.tickets] == [(BLEND, "paper trial")]
    assert broken in capsys.readouterr().out
    assert sorted(asked) == sorted((BLEND, refused, broken))
    asked.clear()
    judge_handoff.hand(home, _door, AFTER)
    assert asked == [broken]


def test_a_strategy_asked_again_is_judged_with_the_last_year_sealed_and_its_ticket_on_fresh_prices(
    store: Path,  # noqa: F811 - the fixture above
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """RB-999: a rule on trial while US shares stand under 110, which they pass in the last year
    alone, keeps its trial when asked again: no price past the sealed day is served it, with
    dividends in or as traded. Its ticket is still made at the last finished session."""
    fund, root = judge_board.funds()[0], store / ROOT
    book.record_rates(root, date(2026, 12, 18), {"GBP": Decimal(1), "USD": Decimal("0.8")})
    _keep(root, BLEND, date(2026, 12, 17))
    _answer(store, Verdict.PAPER_TRIAL, ("luck",), 3.2, ladder="an older ladder")
    fresh = judge_fresh.reader(store, MONDAY)
    assert fresh(fund)[-1].close > 110

    def ask(door: Any, *_: object, **__: object) -> tuple[str, ...]:
        served = (
            door(replace(fund, symbol=fund.symbol + TAG)),
            getattr(door, "traded", door)(fund),
        )
        turned = any(bars_[-1].close > 110 for bars_ in served)
        _answer(store, Verdict.REFUSED if turned else Verdict.PAPER_TRIAL, ("luck",), 3.2)
        return (f"{BLEND}: answered",)

    monkeypatch.setattr(judge_board, "command", ask)
    assert judge_handoff.main(store, fresh, MONDAY) == 0
    given = tickets.handed(root)
    assert [(t.strategy, t.tier) for t in given.tickets] == [(BLEND, "paper trial")]
    assert given.day == date(2026, 12, 18)


def test_every_kind_of_paper_answer_of_an_older_ladder_is_asked_again_or_named_with_why(
    home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RB-853: a named strategy, a month-end form and a card's row, each on paper trial under an
    older ladder, each ends asked again or named with its reason; none is passed over in silence."""
    kinds = (BLEND, "ten-month average" + AT_MONTH_ENDS_TAIL, sorted(card_board.names())[0])
    for name in kinds:
        _answer(home, Verdict.PAPER_TRIAL, ("luck",), 3.2, name, ladder="an older ladder")
    asked: list[str] = []

    def ask(*_: object, only: str | None = None, **__: object) -> tuple[str, ...]:
        asked.append(str(only))
        if only == BLEND:  #: answered again under today's ladder; the others keep nothing
            _answer(home, Verdict.PAPER_TRIAL, ("luck",), 3.2)
        return (f"{only}: not yet held",)

    monkeypatch.setattr(judge_board, "command", ask)
    told = judge_handoff.ask_again(home, AFTER)
    for name in kinds:
        named = [
            line for line in told if line.startswith(f"{name}: ") and len(line) > len(name) + 2
        ]
        assert name in asked or named, f"{name} neither asked again nor named: {told}"
    assert sorted(line.split(":")[0] for line in told) == sorted(kinds[1:]), told


def test_no_strategy_is_handed_over_until_its_own_death_lines_were_kept_before_the_day(
    home: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """No file, no ticket (his 25 Dec): none kept, another's, or its own dated on the day each
    leave the strategy out and say why; its own dated the day before hands it over as before."""
    folder, before = home / ROOT, DAY - timedelta(days=1)
    _answer(home, Verdict.PAPER_TRIAL, ("luck",), 3.2)
    (folder / kill_board.DEATH_LINES_FILE).unlink(missing_ok=True)
    for name, on in [(None, DAY), ("someone-else", before), (BLEND, DAY)]:
        if name is not None:
            _keep(folder, name, on)
        capsys.readouterr()
        assert judge_handoff.main(home, _door, AFTER) == 0
        said = capsys.readouterr().out
        assert [t.strategy for t in tickets.handed(folder).tickets] == [], said
        assert BLEND in said and "death" in said, said
    _keep(folder, BLEND, before)
    assert judge_handoff.main(home, _door, AFTER) == 0
    given = tickets.handed(folder).tickets
    assert [(t.strategy, t.tier, t.symbols) for t in given] == [
        (BLEND, "paper trial", ("VUSA", "XMWX"))
    ]


def test_a_halt_is_kept_in_the_file_though_every_strategy_lacks_death_lines(home: Path) -> None:
    """Leaving a strategy out for want of death lines never lifts the halt the file records."""
    _answer(home, Verdict.PAPER_TRIAL, ("luck",), 3.2)
    (home / ROOT / kill_board.DEATH_LINES_FILE).unlink()
    halt.call(home / ROOT, AFTER, "stopped")
    judge_handoff.hand(home, _door, AFTER)
    given = tickets.handed(home / ROOT)
    assert given.tickets == () and "a halt is in force" in given.no_buys


@pytest.fixture
def filed_before(monkeypatch: pytest.MonkeyPatch) -> None:
    """The planted night stands before the day the four's settings were filed, which the board
    refuses to judge on (`judge_filed.accept`, its own tests): that one check is set aside."""
    monkeypatch.setattr(judge_board, "accept", lambda *_: None)


def _falling(changed: bool = False, flat: bool = False) -> judge_fresh.Door:
    """Weekdays from January 2022 to DAY, US and developed shares rising but for three days in every
    twenty, each its own three, and opening under their close; `changed`, only the bars after the
    sealed day differ; `flat`, no fund ever moves."""
    days = [d for d in (date(2022, 1, 3) + timedelta(n) for n in range(2000)) if d <= DAY]
    days = [d for d in days if d.weekday() < 5]
    moving = [fund.symbol for fund in judge_board.funds()[:2]]

    def door(line: Line) -> Sequence[Bar]:
        price, out, symbol = Decimal(100), list[Bar](), line.symbol.removesuffix(TAG)
        own = 7 if symbol == moving[1] else 0
        for k, on in enumerate(days):
            if symbol in moving and not flat:
                after = changed and on > history_bars.SEALED_TO
                price += (
                    Decimal("-0.9") if (k + own) % 20 >= 17 else Decimal("0.6" if after else "0.3")
                )
            out.append(Bar(on, price - Decimal("0.5"), price, price - 1, price, 0))
        return out

    return door


@pytest.mark.parametrize("name", [BLEND, "dual_momentum"], ids=["at the close", "at the next open"])
@pytest.mark.usefixtures("filed_before")
def test_a_strategy_in_standing_has_its_death_lines_written_from_its_own_backtest_and_a_ticket_the_next_session(  # noqa: E501
    home: Path,
    name: str,
    tmp_path_factory: pytest.TempPathFactory,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """RB-992: the night it has none, they are written from its backtest up to the sealed day, dated
    that session, and it has no ticket; the next session it has one, its lines never made again. The
    sealed year moves no line, and a halt, which stops buys, stops none being written."""
    root, door = home / ROOT, _falling()
    lines = root / kill_board.DEATH_LINES_FILE
    lines.unlink()
    _answer(home, Verdict.PAPER_TRIAL, ("luck",), 3.2, name)
    assert judge_handoff.main(home, door, AFTER) == 0
    assert tickets.handed(root).tickets == ()
    assert f"{name}: no ticket, its death lines were written tonight" in capsys.readouterr().out
    kept, before = kill_board.kept(root, name), lines.read_bytes()
    assert kept is not None
    assert {x.written for x in (kept.fall, kept.cost, kept.turnover, kept.index)} == {DAY}

    def sealed(line: Line) -> Sequence[Bar]:
        return [bar for bar in door(line) if bar.day <= history_bars.SEALED_TO]

    own = judge_backtest.one(name, judge_backtest.Read(sealed))
    assert kept.fall.fall == 1.5 * kill_board.deepest_fall(own["equity"])
    fund = judge_board.funds()[0]
    twin = [float(bar.close) for bar in sealed(replace(fund, symbol=fund.symbol + TAG))]
    index = [new / old - 1 for old, new in pairwise(twin)]
    want = statistics.correlation(own["returns"][1:], index)
    assert kept.index.backtest_correlation == pytest.approx(want)
    done = "close" if name == BLEND else "open"  #: the price its own rule trades at
    prices = [[float(getattr(b, done)) * 100 for b in sealed(f)] for f in judge_board.funds()]
    pence = [round(abs(shares) * prices[n][d]) for d, n, shares in own["trades"]]
    at = [prices[n][d] for d, n, _ in own["trades"]]
    paid = kill_board.one_share_costs(at, judge_book.Costs())
    assert kept.cost.backtest_cost == pytest.approx(statistics.mean(paid))
    a_year = sum(pence) / statistics.mean(own["equity"]) / (len(own["days"]) / 252)
    assert kept.turnover.backtest_turnover == pytest.approx(a_year)

    judge_handoff.main(home, _falling(changed=True), AFTER)  #: the same night again: not made anew
    assert f"{name}: no ticket, death lines written {DAY}, not before" in capsys.readouterr().out
    assert lines.read_bytes() == before

    other = tmp_path_factory.mktemp("halted")
    _count(other)
    (other / ROOT).mkdir()
    halt.call(other / ROOT, AFTER, "stopped")
    _answer(other, Verdict.PAPER_TRIAL, ("luck",), 3.2, name)
    judge_handoff.hand(other, _falling(changed=True), AFTER)
    assert (other / ROOT / kill_board.DEATH_LINES_FILE).read_bytes() == before

    after = venues.sessions("US", DAY + timedelta(1), DAY + timedelta(9))[0]

    def next_door(line: Line) -> Sequence[Bar]:
        return [*door(line), replace(door(line)[-1], day=after)]

    book.record_rates(root, after, {"GBP": Decimal(1), "USD": Decimal("0.8")})
    night = datetime(after.year, after.month, after.day, tzinfo=UTC) + timedelta(days=1, hours=2)
    assert judge_handoff.main(home, next_door, night) == 0
    assert [t.strategy for t in tickets.handed(root).tickets] == [name]
    assert lines.read_bytes() == before


@pytest.mark.parametrize("same", [True, False], ids=["one share already", "another size"])
@pytest.mark.usefixtures("filed_before")
def test_a_cost_line_kept_with_no_size_holds_back_a_ticket_only_where_its_figure_was_another(
    home: Path, same: bool, capsys: pytest.CaptureFixture[str]
) -> None:
    """The lines of 28 Dec 05:23 were at one share but not marked so. The next night's hand-off
    finds the same figure: the line keeps the day it was written, and the ticket goes. Another
    figure is a new line, dated the night's session: no ticket until the next, both figures said."""
    root, door, name = home / ROOT, _falling(), "dual_momentum"
    lines = root / kill_board.DEATH_LINES_FILE
    lines.unlink()
    _answer(home, Verdict.PAPER_TRIAL, ("luck",), 3.2, name)
    assert judge_handoff.main(home, door, AFTER) == 0
    stored = json.loads(lines.read_text(encoding="utf-8"))
    del stored[name]["cost"]["size"]
    if not same:
        stored[name]["cost"]["cost"] /= 5
    lines.write_text(json.dumps(stored), encoding="utf-8")
    capsys.readouterr()
    after = venues.sessions("US", DAY + timedelta(1), DAY + timedelta(9))[0]

    def next_door(line: Line) -> Sequence[Bar]:
        return [*door(line), replace(door(line)[-1], day=after)]

    book.record_rates(root, after, {"GBP": Decimal(1), "USD": Decimal("0.8")})
    night = datetime(after.year, after.month, after.day, tzinfo=UTC) + timedelta(days=1, hours=2)
    assert judge_handoff.main(home, next_door, night) == 0
    kept, told = kill_board.kept(root, name), capsys.readouterr().out
    assert kept is not None and kept.cost.written == (DAY if same else after)
    assert kept.fall.written == DAY
    assert [t.strategy for t in tickets.handed(root).tickets] == ([name] if same else [])
    assert (f"{name}: no ticket, {name}: cost line kept at" in told) is not same


@pytest.mark.usefixtures("filed_before")
def test_a_backtest_that_gives_no_death_lines_is_named_and_stops_no_other_strategys(
    home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One the board refuses, and one whose making breaks, keep nothing and are named with why; the
    strategy after them has its lines. A backtest that never fell has none either."""
    refused, broken = "dual momentum", "ten-month average"
    root, command = home / ROOT, judge_board.command
    (root / kill_board.DEATH_LINES_FILE).unlink()
    for name in (refused, broken, BLEND):
        _answer(home, Verdict.PAPER_TRIAL, ("luck",), 3.2, name)

    def ask(door: judge_fresh.Door, judged: date, *, only: str, **more: Any) -> tuple[str, ...]:
        if only == refused:
            raise judge_board.Refused("too short a history")
        if only == broken:
            raise KeyError("a column")
        return command(door, judged, only=only, **more)

    with monkeypatch.context() as patched:
        patched.setattr(judge_board, "command", ask)
        told = {x.split(":")[0]: x for x in judge_handoff.hand(home, _falling(), AFTER)}
    assert "no death lines could be made for it: Refused: too short a history" in told[refused]
    assert "no death lines could be made for it: KeyError" in told[broken]
    assert [n for n in (refused, broken, BLEND) if kill_board.kept(root, n)] == [BLEND]
    (root / kill_board.DEATH_LINES_FILE).unlink()
    told = {x.split(":")[0]: x for x in judge_handoff.hand(home, _falling(flat=True), AFTER)}
    assert "death lines" in told[BLEND] and "never fell" in told[BLEND]
    assert not (root / kill_board.DEATH_LINES_FILE).exists()


@pytest.mark.usefixtures("filed_before")
def test_death_lines_that_cannot_be_read_or_written_stop_no_other_strategys(
    home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One strategy's lines not read once the night's file is made, and another's not written, are
    each named with why; the strategy after them has its own."""
    unread, unwritten, root = "dual momentum", "ten-month average", home / ROOT
    keep, kept, read = kill_board.keep, kill_board.kept, list[str]()
    (root / kill_board.DEATH_LINES_FILE).unlink()
    for name in (unread, unwritten, BLEND):
        _answer(home, Verdict.PAPER_TRIAL, ("luck",), 3.2, name)

    def reads(folder: Path, strategy: str) -> kill_board.Board | None:
        read.append(strategy)
        if strategy == unread and read.count(unread) > 1:
            raise OSError("the file is held")
        return kept(folder, strategy)

    def writes(folder: Path, strategy: str, board: kill_board.Board) -> None:
        if strategy == unwritten:
            raise OSError("the disk is full")
        keep(folder, strategy, board)

    monkeypatch.setattr(kill_board, "kept", reads)
    monkeypatch.setattr(kill_board, "keep", writes)
    told = {x.split(":")[0]: x for x in judge_handoff.hand(home, _falling(), AFTER)}
    assert "OSError: the file is held" in told[unread]
    assert "OSError: the disk is full" in told[unwritten]
    assert kept(root, unwritten) is None and kept(root, BLEND) is not None
