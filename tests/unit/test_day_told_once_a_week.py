"""day_told: last week's blocked signals reach him once a week, not once a round."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from pathlib import Path

from test_day import ARCHIVE
from test_reports import AAPL

from desk import day_told, halt
from desk.lines import Line
from desk.store import Bar


def test_last_weeks_blocked_signals_are_told_once_a_week_whatever_rounds_run(
    tmp_path: Path,
) -> None:
    """28 and 29 Dec 2026: New York's round told them on Monday, London shut; London's first
    round told them again on Tuesday, and its next, five minutes later, once more."""
    london, bars = next(iter(ARCHIVE.items()))
    told: list[str] = []

    def stop(on: date) -> None:
        order = f"{on:%Y%m%d}-rsi2-{london.symbol}"
        halt.note(tmp_path, on, [halt.Blocked(order, halt.Blocker.GATE, 0, "cap")])

    def look(on: date, held: Mapping[Line, Sequence[Bar]]) -> None:
        day_told._blocked_week(tmp_path, held, on, lambda _name, words: told.append(words))

    stop(date(2026, 12, 22))
    look(date(2026, 12, 28), {AAPL: ()})
    assert len(told) == 1 and "GATE 1 (" in told[0], told
    look(date(2026, 12, 29), {london: bars})
    look(date(2026, 12, 29), {london: ()})
    assert len(told) == 1, f"one week's list was told {len(told)} times: {told}"

    stop(date(2026, 12, 30))
    look(date(2027, 1, 4), {london: ()})
    look(date(2027, 1, 4), {AAPL: ()})
    assert len(told) == 2 and "GATE 1 (" in told[1], f"the next week's list: {told}"
