"""notices - THE PUBLISHED NOTICES ON THE DESK'S LINES (BIC-11): `notices.csv` in the desk's data
folder, filled by hand and only read here, in the kinds of the lifecycle watch. A line with one is
bought no more, and a held one is told once a day; its sales and stops go as ever."""

from __future__ import annotations

import csv
from collections.abc import Mapping, Sequence
from datetime import date
from pathlib import Path

from desk import book
from desk.lifecycle import Kind, Notice, alerts
from desk.lines import POLLED_LINES, Line
from desk.store import Bar

NOTICES_ON = "notices.csv"
NOTICE_COLUMNS = ["symbol", "kind", "day", "source"]


def listed(root: Path) -> tuple[Notice, ...]:
    """The published notices listed in NOTICES_ON, in its order; no file means none, a blank line no
    row. A file that cannot be read, has another head, or holds a row that is not whole is a
    ValueError naming it, never a list without that row."""
    path = root / NOTICES_ON
    try:
        with path.open(newline="", encoding="utf-8-sig") as kept:
            rows = [[cell.strip() for cell in row] for row in csv.reader(kept, strict=True) if row]
    except FileNotFoundError:
        return ()
    except (OSError, UnicodeDecodeError, csv.Error) as unread:
        raise ValueError(f"{path}: cannot be read: {unread}") from unread
    if rows[:1] != [NOTICE_COLUMNS]:
        raise ValueError(f"{path}: its first line is not {','.join(NOTICE_COLUMNS)}")
    return tuple(_notice(path, row) for row in rows[1:])


def _notice(path: Path, row: list[str]) -> Notice:
    """One row as a notice, its symbol in capitals as the master has it, or a ValueError."""
    if len(row) != len(NOTICE_COLUMNS) or not all(row) or "\n" in "".join(row):
        raise ValueError(f"{path}: row {row} is not whole ({', '.join(NOTICE_COLUMNS)})")
    symbol, kind, day, source = row
    try:
        return Notice(symbol.upper(), Kind(kind), date.fromisoformat(day), source)
    except ValueError as wrong:
        raise ValueError(f"{path}: row {row}: {wrong}") from wrong


def _held_lines(root: Path, archive: Mapping[Line, Sequence[Bar]]) -> tuple[list[Line], set[str]]:
    """The lines the ledger holds (the round's own archive last, the master's over the polled
    lists), and the symbols it holds. A held symbol the master does not know gets a stand-in line:
    `lifecycle.alerts` reads only a line's symbol, so its notice is told as held all the same."""
    held = {symbol for symbol, shares in book.positions(root).items() if shares}
    known = {line.symbol: line for line in (*POLLED_LINES, *archive)}
    stand_in = [Line(s, "LSE", "GBP", 1) for s in sorted(held - known.keys())]
    return [known[s] for s in held if s in known] + stand_in, held


def _said(alert: str) -> str:
    """An alert's kind, day and source, without its `LIFECYCLE <symbol> (<state>):` name, which a
    refusal's own words do not carry (so a notes count of the alert finds it once)."""
    return alert.split("): ", 1)[1]


def refusal(root: Path, symbol: str) -> str | None:
    """Why the published notices stop a buy of the line, from the moment one is listed, before its
    day too (BIC-11); a list that cannot be read stops every buy. None: no notice on it."""
    try:
        mine = tuple(n for n in listed(root) if n.symbol == symbol)
    except ValueError as unread:
        return f"the list of published notices is not readable, so nothing is bought: {unread}"
    if not mine:
        return None
    its = [_said(a) for a in alerts(mine, _held_lines(root, {})[0], POLLED_LINES)]
    return f"{symbol} has a published notice: {'; '.join(its) or 'on none of the desk lines'}"


def tell_held(
    root: Path, archive: Mapping[Line, Sequence[Bar]], day: date, tell: book.Tell | None
) -> None:
    """BIC-11: each published notice on a line the ledger holds, on any side and in the round or
    not, and each held line the master bars from an ISA, told once a day (a note named for the day
    is kept once, running_notes). A list that cannot be read is told, and the round goes on."""
    if tell is None:
        return
    held_lines, held = _held_lines(root, archive)
    notices: tuple[Notice, ...] = ()
    try:
        notices = listed(root)
    except ValueError as unread:
        tell(f"{NOTICES_ON} {day}", f"NOTICES NOT READ: {unread}. Nothing is bought.")
    for words in alerts(notices, held_lines, POLLED_LINES):
        tell(f"lifecycle {day} {words}", f"{words}. No more of it is bought.")
    master = {line.symbol: line for line in (*POLLED_LINES, *archive)}
    for symbol in sorted(s for s in held if s in master and master[s].isa is False):
        words = f"LIFECYCLE {symbol} (held): the instrument master records it as a line no ISA"
        tell(f"lifecycle {day} {symbol} no ISA", f"{words} can hold. No more of it is bought.")
