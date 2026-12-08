"""ladder_survivors - a set's survivorship (R-RUNNER-81): each line traded only over the days
it was a member of a list that names it, and one note for each line saying whether its
survivorship was corrected; a line no list names is traded whole and its note says so.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date, timedelta

from desk.lines import Line
from lab import ladder_preflight, members
from lab.cell import Cell
from lab.ladder import END, START

NOT_CORRECTED = "survivorship: not corrected"


def _spells(record: members.Record, line: Line) -> list[tuple[date, date]]:
    """The runs of days in [START, END] the line was on the list, as first and last days."""
    mine = [c for c in reversed(record.changes) if c.symbol == line.symbol and c.day > START]
    open_from = START if line.symbol in record.symbols(START) else None
    spells = []
    for change in mine:
        if change.joined and open_from is None:
            open_from = change.day
        elif not change.joined and open_from is not None:
            spells.append((open_from, change.day - timedelta(days=1)))  #: out on its day
            open_from = None
    return spells + ([(open_from, END)] if open_from is not None else [])


def _names(record: members.Record, line: Line) -> bool:
    """Whether the list's record names the line, today or in its changes."""
    return any(t.venue == line.venue for t in record.today) and line.symbol in (
        {t.symbol for t in record.today} | {c.symbol for c in record.changes}
    )


def window(line: Line, records: Mapping[str, members.Record]) -> tuple[date, date] | None:
    """The days a line was a member of any list that names it, as one window: its longest
    run of membership. None when no list's record names the line: it is traded as it is."""
    named = [r for r in records.values() if _names(r, line)]
    if not named:
        return None
    runs = sorted(run for r in named for run in _spells(r, line))
    merged: list[tuple[date, date]] = []
    for first, last in runs:
        if merged and first <= merged[-1][1] + timedelta(days=1):
            merged[-1] = (merged[-1][0], max(last, merged[-1][1]))
        else:
            merged.append((first, last))
    never = (END, START)  #: no member day: an empty window, which `survivors` leaves out
    return max(merged, key=lambda w: w[1] - w[0]) if merged else never


def _bias(line: Line, first: date, records: Mapping[str, members.Record]) -> str:
    """A line's survivorship note: `members.bias` of the first list naming it, from its first
    day; a line no list names says it is not corrected."""
    for name, record in records.items():
        if _names(record, line):
            return members.bias(name, max(first, members.FIRST))  #: a record starts at FIRST
    return NOT_CORRECTED


def survivors(
    rules: Sequence[str], lines: Sequence[Line], records: Mapping[str, members.Record]
) -> tuple[tuple[Cell, ...], tuple[str, ...]]:
    """Each rule's cells, a line only over the days it was a member, and one note for each
    line saying whether its survivorship was corrected. A line the lists never named is traded
    over the whole window and its note says so; a line that was never a member is left out."""
    windows = {line: window(line, records) for line in lines}
    spans = {line: windows[line] or (START, END) for line in lines}
    notes = tuple(
        f"{line.symbol} ({line.venue}): " + _bias(line, spans[line][0], records)
        for line in lines
        if spans[line][0] <= spans[line][1]
    )
    cells = tuple(
        Cell(rule, line, *spans[line])
        for rule in rules
        for line in lines
        if spans[line][0] <= spans[line][1]
    )
    return cells, notes


def survivorship_said(notes: Sequence[str], lines: int) -> str:
    """The set's survivorship line: how many of its lines, less those left out, no list
    corrected, and how many it left out for a hole no source holds (`ladder_preflight.holed`),
    each line said once (R-RUNNER-575): left out, never also not corrected."""
    said = [note.partition(": ")[::2] for note in notes]  #: "SYM (VENUE)", what is said of it
    out = {who for who, what in said if what.startswith(f"{ladder_preflight.LEFT_OUT}, ")}
    left = sum(what.endswith(NOT_CORRECTED) for who, what in said if who not in out)
    holes = f"; {len(out)} left out, a hole no source holds" if out else ""
    return f"survivorship: {left} of {lines - len(out)} lines not corrected, none guessed{holes}"
