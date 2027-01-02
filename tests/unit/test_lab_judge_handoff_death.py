"""RB-788: a paper strategy past one of its own death lines is handed no ticket, that night or
later; one whose account cannot be read keeps the lines it was last handed."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from last_year import answered
from test_lab_judge_handoff import DAY, home  # noqa: F401 - the fixture, by this name
from test_lab_judge_trial import AFTER, BLEND, _answer, _door

from desk import book, tickets
from desk.broker import Fill
from desk.command import ROOT
from desk.lines import Line
from desk.store import Bar
from lab import (
    death_watch,
    judge_counted,
    judge_handoff,
    judge_rung_command,
    judge_top,
    kill_board,
)
from lab.judge_final import Verdict

DUAL = "dual momentum"
WROTE = DAY - timedelta(days=1)
WIDE = kill_board.Board(
    kill_board.Deaths(0.9, 0.6, WROTE),
    kill_board.CostLine(0.9, 0.7, WROTE),
    kill_board.TurnoverLine(1e6, 5e5, WROTE),
    kill_board.IndexLine(1.0, 0.99, WROTE),
)


def _lines(root: Path, blend: kill_board.Board, dual: kill_board.Board = WIDE) -> None:
    """The two strategies' death lines, as the only ones kept."""
    (root / kill_board.DEATH_LINES_FILE).unlink(missing_ok=True)
    kill_board.keep(root, BLEND, blend)
    kill_board.keep(root, DUAL, dual)


def _handed(root: Path) -> list[str]:
    """The strategies the file there now gives a ticket."""
    return [t.strategy for t in tickets.handed(root).tickets]


def test_a_dear_paper_account_is_stopped_for_good(
    home: Path,  # noqa: F811 - the fixture above
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Handed over; its account unreadable, then dear, then its lines written again, wide."""
    root = home / ROOT
    _answer(home, Verdict.PASSED)
    _answer(home, Verdict.REFUSED, ("luck",), 2.0, name=DUAL)
    answered(home, BLEND)
    monkeypatch.setattr(judge_top, "on_trial", lambda *_: (BLEND, DUAL))
    order = f"{DAY:%Y%m%d}-{tickets.said(BLEND)}-VUSA"
    book._record(root, [Fill("VUSA1.01", order, "VUSA", 1, Decimal(100), DAY)])
    assert death_watch.filled(root, BLEND), "the planted buy is not read as the strategy's own"
    _lines(root, WIDE)
    assert judge_handoff.main(home, _door, AFTER) == 0
    assert _handed(root) == [BLEND, DUAL]  #: inside every line, it keeps its ticket
    first = tickets.handed(root).tickets[0]
    capsys.readouterr()

    dear = replace(WIDE, cost=kill_board.CostLine(1e-9, 8e-10, WROTE))
    with monkeypatch.context() as lost:

        def unread(*_: object) -> kill_board.Record:
            raise ValueError("VUSA has no close on a day")

        lost.setattr(death_watch, "record", unread)
        assert judge_handoff.main(home, _door, AFTER) == 0
    kept = tickets.handed(root).tickets
    unread_said = capsys.readouterr().out

    _lines(root, dear)
    assert death_watch.told(root, [BLEND], _door), "the planted cost breaks no line"
    assert judge_handoff.main(home, _door, AFTER) == 0
    assert _handed(root) == [DUAL], "a strategy past its cost line was handed a ticket"
    said = capsys.readouterr().out
    assert BLEND in said
    assert "paper paid" in said

    assert [t.strategy for t in kept] == [BLEND, DUAL]
    assert (kept[0].symbols, kept[0].late, kept[1].late) == (first.symbols, DAY, None)
    assert "VUSA has no close on a day" in unread_said

    _lines(root, WIDE)
    assert judge_handoff.main(home, _door, AFTER) == 0
    assert _handed(root) == [DUAL], "its lines written again, a stopped strategy came back"
    assert BLEND in capsys.readouterr().out

    #: a ladder with no proven count carries the tickets before, a stopped one's never
    file = root / tickets.TICKETS_ON
    file.write_text(file.read_text("utf-8").replace(DUAL, BLEND), "utf-8")
    assert _handed(root) == [BLEND]
    monkeypatch.setattr(judge_counted, "standing", lambda _: judge_counted.Standing("x", "not"))
    assert judge_handoff.main(home, _door, AFTER) == 0
    assert _handed(root) == []


def test_a_tickets_own_buy_is_stopped_by_its_fall_alone_never_its_costs_or_a_doubted_price(
    home: Path,  # noqa: F811 - the fixture above
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """One share bought as the desk's round names it, past every line but the fall's: its price
    still, then a hundredth of itself (pence read as pounds), then three tenths down."""
    root = home / ROOT
    _answer(home, Verdict.REFUSED, ("luck",), 2.0, name=DUAL)
    monkeypatch.setattr(judge_top, "on_trial", lambda *_: (DUAL,))
    tight = kill_board.Board(
        kill_board.Deaths(0.001, 0.0006, WROTE),  #: under what one share costs to buy
        kill_board.CostLine(1e-9, 8e-10, WROTE),
        kill_board.TurnoverLine(1e-9, 5e-10, WROTE),
        kill_board.IndexLine(-1.0, -1.0, WROTE),
        kill_board.Deaths(0.001, 0.0006, WROTE),
    )
    _lines(root, WIDE, tight)

    def at(times: str) -> judge_handoff.Door:
        """The planted prices, VUSA's last close moved so many times."""

        def door(line: Line) -> list[Bar]:
            *before, last = _door(line)
            moved = last.close * (Decimal(times) if line.symbol == "VUSA" else 1)
            return [*before, replace(last, close=moved)]

        return door

    assert judge_handoff.main(home, _door, AFTER) == 0
    assert "on its ticket" not in capsys.readouterr().out
    assert "no fill yet" in judge_top.paper(root, DUAL)
    order = f"{DAY:%Y%m%d}-{tickets.FRONT}{DUAL}-VUSA"
    book._record(root, [Fill("VUSA2.01", order, "VUSA", 1, Decimal(100), DAY)])
    assert judge_handoff.main(home, _door, AFTER) == 0
    named = f"{DUAL}: bought on its ticket: its fall line at one share stops those buys"
    assert named in capsys.readouterr().out
    assert "no fill yet" not in judge_top.paper(root, DUAL)

    (only,) = death_watch.told(root, [DUAL], _door)
    assert only.startswith(named), "told past a line with its price where it was bought"
    (_, doubted) = death_watch.told(root, [DUAL], at("0.01"))
    assert doubted.startswith(f"{DUAL}: not set beside its death lines: VUSA")
    #: the 30% fall is the market's own, on the desk's record (a fall nobody records waits)
    monkeypatch.setitem(judge_rung_command.TRUE, "VUSA", {str(DAY): 0.7})
    (_, fell) = death_watch.told(root, [DUAL], at("0.7"))
    assert f"fall line, {DUAL}: broken: paper fell 30.0%, past the line 0.1%" in fell
    assert judge_handoff.main(home, at("0.7"), AFTER) == 0
    assert named in capsys.readouterr().out
    assert _handed(root) == [], "a ticket's own buy past its fall line kept its ticket"

    #: its own order beside the ticket's keeps all its lines, and the ticket's fall is still told
    own = f"{DAY:%Y%m%d}-{tickets.said(DUAL)}-ISF"
    book._record(root, [Fill("ISF1.01", own, "ISF", 1, Decimal(100), DAY)])
    both = death_watch.told(root, [DUAL], at("0.7"))
    assert any(said.startswith(f"cost line, {DUAL}: broken: paper paid") for said in both), both
    assert fell in both
    (root / kill_board.DEATH_LINES_FILE).unlink()
    assert len(death_watch.told(root, [DUAL], _door)) == 2, "one reason told once an account"
