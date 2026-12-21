"""The judged strategies' tickets handed to the desk, and the first paper order they end in."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from test_lab_judge_fresh import MONDAY
from test_lab_judge_fresh import home as store  # noqa: F401 - the fixture, by this name
from test_lab_judge_trial import AFTER, BLEND, _answer, _count, _door

from desk import bars, book, day, halt, strategy, tickets, venues
from desk.broker import Pretend
from desk.command import PREFLIGHTS, ROOT
from desk.lines import LINES, Line
from desk.orders import Settings
from desk.store import Bar
from lab import (
    history_bars,
    judge_board,
    judge_fresh,
    judge_handoff,
    judge_results,
    judge_top,
)
from lab.judge_final import Verdict

DAY = _door(judge_board.funds()[0])[-1].day  #: the planted funds' last close


@pytest.fixture
def home(tmp_path: Path) -> Path:
    _count(tmp_path)
    (tmp_path / ROOT).mkdir()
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
        (Verdict.PAPER_TRIAL, ("walk",), 4.5, None),
        (Verdict.REFUSED, ("costs",), 4.5, None),
        (Verdict.UNPROVEN, (), 4.5, None),
    ],
)
def test_only_a_pass_or_a_trial_of_its_own_merit_is_handed_over_with_its_london_twins(
    home: Path, verdict: Verdict, refused: tuple[str, ...], luck: float, tier: str | None
) -> None:
    """An older pass beneath a newer answer hands nothing over; nor does a rule never judged."""
    _answer(home, Verdict.PASSED)
    _answer(home, verdict, refused, luck)
    assert judge_handoff.main(home, _door, AFTER) == 0
    given = tickets.handed(home / ROOT)
    assert given.day == DAY
    want = [(BLEND, tier, ("VUSA", "XMWX"))] if tier else []
    assert [(t.strategy, t.tier, t.symbols) for t in given.tickets] == want
    assert all(t.judged == "judged in dollars only" for t in given.tickets)
    assert all(given.newest[t.strategy] == t.answer for t in given.tickets)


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


def test_a_halted_desk_is_handed_nothing_new(
    home: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The ticket's own refusal (judge_ticket.make), said by name."""
    _answer(home, Verdict.PASSED)
    halt.call(home / ROOT, AFTER, "stopped")
    assert judge_handoff.main(home, _door, AFTER) == 1
    assert "a halt is in force" in capsys.readouterr().out
    assert not (home / ROOT / tickets.TICKETS_ON).exists()


def test_one_of_the_weathers_best_five_is_handed_over_after_the_passes(
    home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _answer(home, Verdict.PASSED)
    _answer(home, Verdict.REFUSED, ("luck",), 2.0, name="dual momentum")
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
