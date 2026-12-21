"""The judged strategies' tickets handed to the desk, and the first paper order they end in."""

from __future__ import annotations

import json
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from test_lab_judge_top import BLEND, DAYS, DUAL, NOW, _answer, _door

from desk import day, strategy, tickets, venues
from desk.broker import Pretend
from desk.command import PREFLIGHTS, ROOT
from desk.lines import LINES, Line
from desk.orders import Settings
from desk.store import Bar
from lab import judge_counted, judge_handoff, judge_results, judge_top
from lab.judge_final import Verdict


@pytest.fixture
def home(tmp_path: Path) -> Path:
    judge_counted.keep(tmp_path, judge_counted.mark(), {}, (), NOW)
    (tmp_path / ROOT).mkdir()
    return tmp_path


def test_the_desk_reads_the_boards_own_answers_file() -> None:
    assert judge_results.RESULTS == tickets.ANSWERS


def test_a_pass_goes_before_the_best_five_and_each_holds_the_london_twins(home: Path) -> None:
    _answer(home, DUAL, verdict=Verdict.PASSED, luck=5.0)
    _answer(home, BLEND, "luck", "walk")
    judge_top.rank(home, _door, NOW)
    assert judge_handoff.main(home, _door) == 0
    given = tickets.handed(home / ROOT)
    assert given.day == DAYS[-1]
    assert [(t.strategy, t.tier) for t in given.tickets] == [
        ("dual momentum", "passed"),
        ("trend blend", "top five"),
    ]
    assert given.tickets[1].symbols == ("VUSA", "XMWX")
    assert all(given.newest[t.strategy] == t.answer for t in given.tickets)


def test_a_strategy_whose_answer_turned_is_handed_no_more(home: Path) -> None:
    _answer(home, DUAL, verdict=Verdict.PASSED, luck=5.0)
    judge_handoff.hand(home, _door)
    assert len(tickets.handed(home / ROOT).tickets) == 1
    _answer(home, DUAL, "survival")
    judge_handoff.hand(home, _door)
    assert tickets.handed(home / ROOT).tickets == ()


def test_prices_that_end_on_different_days_leave_the_file_as_it_was(
    home: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _answer(home, DUAL, verdict=Verdict.PASSED, luck=5.0)
    judge_handoff.hand(home, _door)
    before = (home / ROOT / tickets.TICKETS_ON).read_bytes()

    def short(line: Line) -> list[Bar]:
        bars = list(_door(line))
        return bars[:-1] if line.symbol.startswith("EFA-") else bars

    assert judge_handoff.main(home, short) == 1
    assert "refused: no tickets handed over" in capsys.readouterr().out
    assert (home / ROOT / tickets.TICKETS_ON).read_bytes() == before
    assert [p.name for p in (home / ROOT).iterdir()] == [tickets.TICKETS_ON]


def test_a_planted_pass_ends_in_one_placed_paper_order_and_its_recorded_cost(
    home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RB-388's own proof: the board's kept pass, handed over, is a share of its London fund at the
    pretend broker next session, and once sold its cost is on the strategy's own record."""
    monkeypatch.setattr(strategy, "STRATEGIES", {})
    _answer(home, BLEND, verdict=Verdict.PASSED, luck=5.0)
    judge_handoff.hand(home, _door)
    last, root = DAYS[-1], home / ROOT
    on, after = venues.sessions("LSE", last + timedelta(1), last + timedelta(9))[:2]
    assert venues.sessions("US", last + timedelta(1), on) == ()  #: shut: `last` is still newest
    vusa, fifty = next(x for x in LINES if x.symbol == "VUSA"), Decimal(50)
    bars = [Bar(d, fifty, fifty, fifty, fifty, 10**7) for d in (last, on, after)]
    broker, room = Pretend({vusa: bars}, {}), Settings(Decimal(234_000))

    def round_(at: date) -> list[tuple[str, int]]:
        broker.open(at)
        with (root / PREFLIGHTS).open("a", encoding="utf-8") as out:
            out.write(f"PREFLIGHT {at:%a %d %b}: READY. all.\n")
        saved = {vusa: [b for b in bars if b.day < at]}
        handed, rates = tickets.handed(root), {"GBP": Decimal(1), "USD": Decimal("0.8")}
        sent = day.trade(root, saved, broker, room, at, rates, handed=handed)
        return [(s.order_id, s.filled) for s in sent]

    assert round_(on) == [(f"{last:%Y%m%d}-inc_board trend blend-VUSA", 1)]
    assert broker.holdings() == broker.stops() == (("VUSA", 1),)
    assert "holds now 1 VUSA" in judge_top.paper(root, BLEND)
    _answer(home, BLEND, "survival")
    judge_handoff.hand(home, _door)
    assert round_(after) == [(f"{on:%Y%m%d}-inc_board trend blend-VUSA", 1)]
    assert broker.holdings() == broker.stops() == ()
    got = tickets.record(root, BLEND)
    assert (got.trades, got.held) == (1, {}) and got.pounds < 0
    assert judge_top.paper(root, BLEND) == (
        f"paper result: {got.pounds:+.2f} pounds after costs on 1 closed trades"
    )
    assert json.loads((root / tickets.TICKETS_ON).read_text(encoding="utf-8"))["tickets"] == []
