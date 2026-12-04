"""Set TRAWL: the trawl's winners enter the ladder with their family's whole trial count (B6)."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from desk.lines import LINES
from lab import ladder, ladder_set_trawl, members, trawl_board, trials
from lab.cell import Cell
from lab.ladder_set_trawl import TRAWL
from lab.trawl_board import Refused, Winner


def _trawled(home: Path, family: dict[str, int]) -> None:
    """The trawl's register: each row's question and that many trials of it, on several lines."""
    register = home / ladder_set_trawl.TRIALS
    trials.start(register)
    for row, many in family.items():
        trials.ask(register, f"trawl {row}")
        names = [f"{row}[n={n}] abc on L{n % 3} on US, 2000 to 2026" for n in range(many)]
        trials.enter(register, f"trawl {row}", names)


def _won(row: str, line: str, many: int, rule: str = "") -> Winner:
    return Winner(line, row, rule or f"{row}[n=7]", ("7",), 2, many, 0.97, 1.1, "2.5", "2.1")


def test_a_trawl_winner_enters_the_ladder_with_its_trial_count(tmp_path: Path) -> None:
    _trawled(tmp_path, {"ema": 47, "rsi": 12})
    board = [_won("ema", "AAA.US", 47), _won("ema", "BBB.US", 47), _won("rsi", "AAA.US", 12)]
    trawl_board.write(tmp_path / ladder_set_trawl.BOARD, [*board, Refused("CCC.US", "rsi", "no")])
    read = ladder_set_trawl.winners(tmp_path)
    assert read == tuple(board)  #: the board as written, the refused left out
    assert ladder_set_trawl.entered(tmp_path, read) == 47 + 12  #: each family once, never one
    register = ladder.begun(tmp_path, (), TRAWL)[0].with_suffix(".trials.jsonl")
    assert trials.count(register, TRAWL.question) == 59  #: a second entry counts nothing again


def test_a_board_counting_more_than_the_trawl_entered_is_refused(tmp_path: Path) -> None:
    _trawled(tmp_path, {"ema": 5})
    with pytest.raises(ValueError, match="ema.*47 trials.*5"):
        ladder_set_trawl.entered(tmp_path, (_won("ema", "AAA.US", 47),))
    with pytest.raises(FileNotFoundError, match="trawl-winners.json"):
        ladder_set_trawl.winners(tmp_path)


def test_every_winner_is_a_cell_or_named_never_dropped() -> None:
    old, late, third = LINES[:3]  #: one venue, as a list's lines are
    left = (
        members.Change(date(1999, 6, 1), late.symbol, False),
        members.Change(date(1998, 1, 1), late.symbol, True),
    )
    records = {"list": members.Record((third,), left)}  #: late left it before the window
    board = tuple(
        _won("trend", f"{one.symbol}.{one.venue}", 3, "faber_tactical") for one in (old, late, old)
    )
    todo, notes = ladder_set_trawl.cells(board, (old, late), records)
    assert todo == (
        Cell("faber_tactical", old, ladder.START, ladder.END),
    )  #: once, however often won
    said = f"{late.symbol}.{late.venue}: faber_tactical won the trawl, "
    assert notes[-1] == said + ladder_set_trawl.NO_MEMBER_DAY  #: named, never dropped
    with pytest.raises(ValueError, match="does not hold"):
        ladder_set_trawl.cells(board, (old,), records)
