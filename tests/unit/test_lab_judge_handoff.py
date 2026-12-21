"""The judged strategies' tickets handed to the desk, and the first paper order they end in."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from test_lab_judge_trial import BLEND, _answer, _count, _door

from desk import book, day, strategy, tickets, venues
from desk.broker import Pretend
from desk.command import PREFLIGHTS, ROOT
from desk.lines import LINES, Line
from desk.orders import Settings
from desk.store import Bar
from lab import judge_board, judge_handoff, judge_results
from lab.judge_final import Verdict

DAY = _door(judge_board.funds()[0])[-1].day  #: the planted funds' last close


@pytest.fixture
def home(tmp_path: Path) -> Path:
    _count(tmp_path)
    (tmp_path / ROOT).mkdir()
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
    assert judge_handoff.main(home, _door) == 0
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
    judge_handoff.hand(home, _door)
    before = (home / ROOT / tickets.TICKETS_ON).read_bytes()

    def behind(line: Line) -> list[Bar]:
        bars = list(_door(line))
        return bars[:-1] if line.symbol.startswith("EFA-") else bars

    assert judge_handoff.main(home, behind) == 1
    assert "refused: no tickets handed over" in capsys.readouterr().out
    assert (home / ROOT / tickets.TICKETS_ON).read_bytes() == before
    assert [p.name for p in (home / ROOT).iterdir()] == [tickets.TICKETS_ON]


def test_a_share_bought_on_a_ticket_is_sold_once_the_board_refuses_its_strategy(
    home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A kept pass, handed over, is one share of its London fund next session; its answer turned
    and handed over again, the share is sold and the trade's costs are on the book."""
    monkeypatch.setattr(strategy, "STRATEGIES", {})
    _answer(home, Verdict.PASSED)
    judge_handoff.hand(home, _door)
    root = home / ROOT
    on, after = venues.sessions("LSE", DAY + timedelta(1), DAY + timedelta(9))[:2]
    vusa, fifty = next(x for x in LINES if x.symbol == "VUSA"), Decimal(50)
    bars = [Bar(d, fifty, fifty, fifty, fifty, 10**7) for d in (DAY, on, after)]
    broker, room = Pretend({vusa: bars}, {}), Settings(Decimal(234_000))

    def round_(at: date) -> list[tuple[str, int]]:
        broker.open(at)
        with (root / PREFLIGHTS).open("a", encoding="utf-8") as out:
            out.write(f"PREFLIGHT {at:%a %d %b}: READY. all.\n")
        saved = {vusa: [b for b in bars if b.day < at]}
        handed, rates = tickets.handed(root), {"GBP": Decimal(1), "USD": Decimal("0.8")}
        sent = day.trade(root, saved, broker, room, at, rates, handed=handed)
        return [(s.order_id, s.filled) for s in sent]

    assert round_(on) == [(f"{DAY:%Y%m%d}-inc_board trend blend-VUSA", 1)]
    assert broker.holdings() == broker.stops() == (("VUSA", 1),)
    _answer(home, Verdict.REFUSED, ("survival",))
    judge_handoff.hand(home, _door)
    assert tickets.handed(root).tickets == ()
    assert round_(after) == [(f"{on:%Y%m%d}-inc_board trend blend-VUSA", 1)]
    assert broker.holdings() == broker.stops() == ()
    (trip,) = book.round_trips(root, LINES)
    assert trip.gross == 0 and trip.costs.total > 0 and trip.profit == -trip.costs.total
