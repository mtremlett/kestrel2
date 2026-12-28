"""RB-788: a strategy on paper is set beside its own four death lines in the nightly note."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from test_lab_judge_top import BLEND, DAYS, DUAL, NOW, _answer, _door

from desk import book
from desk.broker import Fill
from desk.command import ROOT
from desk.lines import TAG, Line
from desk.store import Bar
from lab import death_watch, judge_board, judge_counted, judge_top, kill_board

HELD = DAYS[DAYS.index(date(2026, 6, 8)) :][:7]  #: bought on the first, sold on the last
WROTE = date(2026, 6, 1)
WIDE = kill_board.Board(
    kill_board.Deaths(0.9, 0.6, WROTE),
    kill_board.CostLine(0.9, 0.7, WROTE),
    kill_board.TurnoverLine(1e6, 5e5, WROTE),
    kill_board.IndexLine(1.0, 0.99, WROTE),
)
TIGHT = kill_board.Board(
    kill_board.Deaths(0.05, 0.03, WROTE),
    kill_board.CostLine(1e-6, 8e-7, WROTE),
    kill_board.TurnoverLine(1.0, 0.5, WROTE),
    kill_board.IndexLine(0.3, 0.1, WROTE),
)
#: each line's words, and the least and most its figure may be, worked by hand: 100 pounds in, 90
#: out; 190 traded on about 94, a trial under a year old read as one; the index has its own shape
SAID = {
    "fall": (r"paper fell ([\d.]+)%", 10.0, 20.0),
    "cost": (r"paper paid ([\d.]+)%", 0.0, 6.0),
    "turnover": (r"paper traded ([\d.]+) times", 1.9, 2.1),
    "index": (r"paper moved ([\d.]+) with the index", 0.7, 1.0),
}


def _priced(line: Line) -> Sequence[Bar]:
    """The planted prices: the London line falls a tenth while held, the index in its shape."""
    bars = list(_door(line))
    index = line.symbol == judge_board.funds()[0].symbol + TAG
    for day, close in zip(HELD, [100, 98, 99, 94, 96, 91, 90], strict=True):
        n = DAYS.index(day)
        at = bars[n].close * (Decimal(900 + close) / 1000) if index else Decimal(close)
        if index or line.symbol in ("VUAG", "EQQQ"):
            bars[n] = Bar(day, at, at, at, at, 0)
    return bars


def _gapped(line: Line) -> Sequence[Bar]:
    """The same prices, one held day's close of the London line lost."""
    return [b for b in _priced(line) if line.symbol != "VUAG" or b.day != HELD[2]]


def _trip(root: Path, name: str, symbol: str, held: Sequence[date] = HELD) -> None:
    """One share bought on the first held day at 100 and sold on the last at 90."""
    made = [
        Fill(f"{symbol}{n}.01", f"{day:%Y%m%d}-{name}-{symbol}", symbol, n, Decimal(price), day)
        for day, n, price in ((held[0], 1, 100), (held[-1], -1, 90))
    ]
    book._record(root, made)


def test_the_nightly_note_names_a_paper_trial_past_a_death_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Each line broken alone, all four, and none; no lines kept and a lost close are told."""
    for case in [(part,) for part in SAID] + [tuple(SAID), ()]:
        home = tmp_path / ("-".join(case) or "none")
        root = home / ROOT
        root.mkdir(parents=True)
        judge_counted.keep(home, judge_counted.mark(), {}, (), NOW)
        _answer(home, BLEND, "luck")
        _answer(home, DUAL, "survival")
        for day in HELD:
            book.record_rates(root, day, {"GBP": Decimal(1)})
        _trip(root, BLEND, "VUAG")
        if not case:
            _trip(root, DUAL, "EQQQ")
        board = replace(WIDE, **{part: getattr(TIGHT, part) for part in case})
        kill_board.keep(root, BLEND, board)
        judge_top.main(home, _priced, NOW)
        note = capsys.readouterr().out
        for part, (words, least, most) in SAID.items():
            found = re.findall(words, note)
            assert len(found) == (part in case), f"{case}: {part} told {found}"
            assert all(least < float(figure) <= most for figure in found), (part, found)
        named = [line for line in note.splitlines() if "broken: paper" in line]
        assert all(BLEND in line for line in named), "a broken line without its strategy"
        unkept = f"{DUAL}: no death lines kept"
        assert note.count(unkept) == (not case), "a strategy with no lines kept is told so, once"
    judge_top.main(home, _priced, NOW, _gapped)
    note = capsys.readouterr().out
    assert f"{BLEND}: not set beside its death lines: VUAG has no close on {HELD[2]}" in note
    assert f"{DUAL}: no death lines kept" in note, "one strategy's fault ends only its own"


def test_a_years_trading_counts_the_sessions_in_cash_and_never_less_than_a_year(
    tmp_path: Path,
) -> None:
    """Worked by hand: 190 traded on about 90 is 2.1 times, over the 504 sessions since the first
    buy half that a year; a share only bought is once its account on its first day, not 252."""
    old = DAYS[-504:][:7]
    for day in (*old, DAYS[-1]):
        book.record_rates(tmp_path, day, {"GBP": Decimal(1)})
    _trip(tmp_path, BLEND, "VUAG", old)
    _trip(tmp_path, DUAL, "EQQQ", DAYS[-1:] * 2)
    sold = death_watch.record(tmp_path, death_watch.filled(tmp_path, BLEND), _door)
    assert sold.yearly_turnover == pytest.approx(1.05, abs=0.03)
    bought = [f for f in death_watch.filled(tmp_path, DUAL) if f.quantity > 0]
    assert death_watch.record(tmp_path, bought, _door).yearly_turnover == pytest.approx(1, abs=0.05)
