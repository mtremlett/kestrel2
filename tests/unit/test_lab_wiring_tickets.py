"""The wiring tests: a trade's whole life on paper while the ladder is proved, and no proof."""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from last_year import answered
from test_lab_judge_handoff import _keep, home  # noqa: F401 - home is a fixture
from test_lab_judge_trial import AFTER, BLEND, _answer, _door

from desk import book, day, halt, simcity_fills, strategy, tickets, venues
from desk.broker import Pretend
from desk.command import PREFLIGHTS, ROOT
from desk.lines import LINES, Line
from desk.orders import Settings
from desk.store import Bar
from lab import (
    death_watch,
    judge_board,
    judge_counted,
    judge_handoff,
    judge_trial,
    kill_board,
    slippage,
    wiring_tickets,
)
from lab.judge_final import Verdict

NIGHTS = venues.sessions("US", date(2026, 10, 12), date(2026, 10, 23))
VUSA = next(x for x in LINES if x.symbol == "VUSA")
TEST = tickets.WIRING + BLEND
RATES = {"GBP": Decimal(1), "USD": Decimal("0.8")}


@pytest.fixture
def root(home: Path, monkeypatch: pytest.MonkeyPatch) -> Path:  # noqa: F811 - the fixture above
    """The desk's folder, a paper trial kept by an older ladder beside its death lines, and every
    road to a rung raising when asked."""
    _answer(home, Verdict.PAPER_TRIAL, ("luck",), 3.2, ladder="an older ladder")
    answers, made = home / tickets.BOARD_KEPT, home / ROOT
    answers.write_text(answers.read_text("utf-8").replace("2026-12-21", "2026-10-01"), "utf-8")
    _keep(made, BLEND, NIGHTS[0] - timedelta(days=9))
    _fall_line(made, 0.5)
    monkeypatch.setattr(strategy, "STRATEGIES", {})

    def asked(*_: Any, **__: Any) -> Any:
        raise AssertionError("a rung was asked")

    for road in ("asked_whole", "extend", "_asked", "answered", "_rows"):
        monkeypatch.setattr(judge_board, road, asked)
    monkeypatch.setattr(judge_handoff, "ask_again", asked)
    return made


def _fall_line(root: Path, fall: float) -> None:
    line = kill_board.Deaths(fall, fall / 2, NIGHTS[0] - timedelta(days=9))
    span = kill_board.Range(-0.5, 0.5, 60, NIGHTS[0])
    kill_board.keep_ticket(root, BLEND, line, span)


def _night(root: Path, on: date) -> int:
    """The command run after a session's close."""

    def door(line: Line) -> Sequence[Bar]:
        return [bar for bar in _door(line) if bar.day <= on]

    book.record_rates(root, on, RATES)
    now = datetime.combine(on + timedelta(1), time(2), UTC)
    return wiring_tickets.main(root.parent, door, now)


class Rounds:
    """The desk's own rounds on a pretend broker, VUSA alone on sale at 50 pounds."""

    def __init__(self, root: Path) -> None:
        fifty = Decimal(50)
        self.root, self.bars = root, [Bar(d, fifty, fifty, fifty, fifty, 10**7) for d in NIGHTS]
        self.broker = Pretend({VUSA: self.bars}, {})

    def trade(self, on: date) -> list[tuple[str, int]]:
        self.broker.open(on)
        with (self.root / PREFLIGHTS).open("a", encoding="utf-8") as out:
            out.write(f"PREFLIGHT {on:%a %d %b}: READY. all.\n")
        saved, room = {VUSA: [b for b in self.bars if b.day < on]}, Settings(Decimal(234_000))
        given = tickets.handed(self.root)
        sent = day.trade(self.root, saved, self.broker, room, on, RATES, handed=given)
        return [(s.order_id, s.filled) for s in sent]


def _order(on: date, name: str = TEST) -> str:
    return f"{on:%Y%m%d}-{tickets.FRONT}{name}-VUSA"


def test_a_wiring_test_is_bought_held_and_sold_with_no_rung_asked_and_is_no_proof(
    root: Path,
) -> None:
    """The whole life of one share: bought with a stop under it, held three sessions, sold, the
    books agreeing; and no count of a strategy's paper, nor the pot's kept cost, reads it."""
    desk = Rounds(root)
    assert _night(root, NIGHTS[0]) == 0
    (one,) = tickets.handed(root).tickets  #: it wants XMWX too, which the desk does not trade
    assert (one.strategy, one.tier, one.symbols) == (TEST, "wiring test", ("VUSA",))
    assert "WIRING TEST: no proof" in one.judged
    assert desk.trade(NIGHTS[1]) == [(_order(NIGHTS[0]), 1)]
    assert desk.broker.holdings() == desk.broker.stops() == (("VUSA", 1),)
    for on, after in zip(NIGHTS[1:3], NIGHTS[2:4], strict=True):
        assert _night(root, on) == 0
        assert desk.trade(after) == []
    assert _night(root, NIGHTS[3]) == 0
    assert desk.trade(NIGHTS[4]) == [(_order(NIGHTS[3]), 1)]
    assert desk.broker.holdings() == desk.broker.stops() == ()
    assert book.positions(root) == {} and book.reconcile(root, desk.broker) == ()

    (trip,) = book.round_trips(root, LINES)
    assert death_watch.filled(root, BLEND) == [] == death_watch.ticket_buyers(root, [BLEND])
    assert judge_trial.passed(root.parent) == judge_trial.on_trial(root.parent) == ()
    bought = book.fills(root)[0]
    assert simcity_fills._Board(root.parent).unbacked(bought) == []
    assert slippage._pot(root.parent, book.fills(root), {}).verdict == "unjudged"
    assert "the wiring tests' tickets" in slippage.earned([trip], 0)
    assert "none, no closed trade" in slippage.earned([trip], 0)


@pytest.mark.parametrize(
    ("name", "tier"), [(TEST, "passed"), (TEST, "paper trial"), (BLEND, tickets.WIRING_TEST)]
)
def test_a_wiring_test_can_never_stand_as_a_judged_ticket(root: Path, name: str, tier: str) -> None:
    assert _night(root, NIGHTS[0]) == 0
    file = root / tickets.TICKETS_ON
    kept = json.loads(file.read_text(encoding="utf-8"))
    kept["tickets"][0] |= {"strategy": name, "tier": tier}
    file.write_text(json.dumps(kept), encoding="utf-8")
    with pytest.raises(ValueError, match="says so in its name and its tier"):
        tickets.handed(root)


def test_it_ends_by_itself_once_the_ladder_is_proved_and_has_put_a_strategy_on_paper(
    root: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data, file = root.parent, root / tickets.TICKETS_ON
    _answer(data, Verdict.PAPER_TRIAL, ("luck",), 3.2)
    assert not wiring_tickets.ended(data), "counted, its attack tests not yet whole"
    answered(data, "another")
    assert judge_counted.standing(data).validated
    assert _night(root, NIGHTS[0]) == 0
    assert "wiring test ended" in capsys.readouterr().out and not file.exists()


def test_a_halt_stops_every_wiring_buy_and_a_stale_price_leaves_the_file_as_it_was(
    root: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    halt.call(root, AFTER, "a test")
    assert _night(root, NIGHTS[0]) == 0
    assert "halt" in tickets.handed(root).no_buys
    before = (root / tickets.TICKETS_ON).read_bytes()
    late = datetime.combine(NIGHTS[3] + timedelta(1), time(2), UTC)
    door = lambda line: [b for b in _door(line) if b.day <= NIGHTS[1]]  # noqa: E731
    assert wiring_tickets.main(root.parent, door, late) == 1
    assert (root / tickets.TICKETS_ON).read_bytes() == before
    assert "no wiring tickets written" in capsys.readouterr().out


def test_a_wiring_test_past_its_fall_line_is_sold_and_stopped_for_good(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    desk = Rounds(root)
    _night(root, NIGHTS[0])
    desk.trade(NIGHTS[1])
    with monkeypatch.context() as fallen:
        fallen.setattr(death_watch, "_against", lambda *_: (["its fall passed the line"], ""))
        assert _night(root, NIGHTS[1]) == 0
    assert tickets.handed(root).tickets == ()
    assert desk.trade(NIGHTS[2]) == [(_order(NIGHTS[1]), 1)]
    assert _night(root, NIGHTS[2]) == 0
    assert tickets.handed(root).tickets == ()


def test_a_wiring_test_whose_fall_line_cannot_be_asked_buys_nothing(
    root: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def lost(*_: Any, **__: Any) -> None:
        raise ValueError("its backtest never fell")

    monkeypatch.setattr(judge_handoff, "_ticket", lost)
    assert _night(root, NIGHTS[0]) == 0
    assert tickets.handed(root).tickets == ()
    assert "its fall line cannot be asked: its backtest never fell" in capsys.readouterr().out


def test_an_earlier_tickets_share_is_kept_while_wanted_and_never_added_to(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The share a strategy's own ticket bought is no wiring test's: it is held, its line given to
    nobody, and nothing more is bought in its name."""
    monkeypatch.setattr(death_watch, "_against", lambda *_: ([], ""))  #: inside its fall line
    desk, answer = Rounds(root), json.loads((root.parent / tickets.BOARD_KEPT).read_text("utf-8"))
    row = {"strategy": BLEND, "tier": "paper trial", "symbols": ["VUSA"], "answer": answer}
    file = {"day": NIGHTS[0].isoformat(), "tickets": [row | {"judged": tickets.DOLLARS}]}
    (root / tickets.TICKETS_ON).write_text(json.dumps(file), encoding="utf-8")
    assert desk.trade(NIGHTS[1]) == [(_order(NIGHTS[0], BLEND), 1)]
    assert _night(root, NIGHTS[1]) == 0
    (earlier,) = tickets.handed(root).tickets
    assert (earlier.strategy, earlier.symbols, earlier.late) == (BLEND, ("VUSA",), NIGHTS[1])
    desk.trade(NIGHTS[2])
    assert desk.broker.holdings() == (("VUSA", 1),)


def test_each_line_goes_to_one_strategy_and_a_strategy_in_its_turn() -> None:
    wants = {"a": ["X", "Y", "Z"], "b": ["X", "Y"], "c": ["X"]}
    given = wiring_tickets._allotted(wants, {"b": ["Y"]}, {"Y", "W"})
    assert given == {"a": ["X", "Z"], "b": ["Y"], "c": []}
