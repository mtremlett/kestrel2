"""THE BANK RATE, read from the sterling overnight rate already collected (RB-1275).

SONIA sits a few hundredths under the Bank Rate, which moves in quarter points: each figure is
rounded to the nearest quarter, and each change is added to the file the day's interest reads."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from desk import bars, collector
from desk.command_names import ROOT
from desk.day_told import BANK_RATE, bank_rates

OVERNIGHT = "IUDSOIA"  #: SONIA, as FRED names it
KEPT_FROM = date(2026, 1, 1)
RATE_STEP = Decimal("0.25")
FURTHEST = Decimal("0.10")  #: a figure further than this from any quarter is not read as a rate


def _overnight(root: Path, now: datetime) -> tuple[tuple[date, Decimal], ...]:
    """The kept overnight rate; empty when no store, or nothing collected into it, is there."""
    file = root / bars.HISTORY
    if not file.is_file():
        return ()
    with closing(sqlite3.connect(file.as_uri() + "?mode=ro", uri=True, timeout=bars.WAIT)) as store:
        if not store.execute("SELECT 1 FROM sqlite_master WHERE name = 'raw'").fetchone():
            return ()
    return collector.macro(root, OVERNIGHT, now)


def _changes(
    figures: tuple[tuple[date, Decimal], ...], kept: list[tuple[date, Decimal]]
) -> tuple[list[str], list[str]]:
    """The lines to add after the last one kept, and the figures near no quarter point."""
    since, rate = (kept[-1][0], kept[-1][1] * 100) if kept else (date.min, None)
    new, odd = list[str](), list[str]()
    for day, figure in figures:
        if day < KEPT_FROM or day <= since:
            continue
        near = (figure / RATE_STEP).quantize(Decimal(1)) * RATE_STEP
        if abs(figure - near) > FURTHEST:
            odd.append(f"{day} is {figure}")
        elif near != rate:
            rate = near
            new.append(f"{day} {near}\n")
    return new, odd


def _added(root: Path, now: datetime) -> tuple[str, bool]:
    """Each change after the last line kept, added in the desk's own folder, where the day reads
    them; lines already there stay."""
    figures = _overnight(root, now)
    if not figures:
        return "bank rate: no overnight rate is held, nothing written", False
    desk = root / ROOT
    new, odd = _changes(figures, bank_rates(desk, date.max))
    if new:
        path = desk / BANK_RATE
        held = path.read_text("utf-8") if path.is_file() else ""  # bounded: a line a change
        gap = "\n" if held and not held.endswith("\n") else ""
        with path.open("a", encoding="utf-8") as lines:  # appended: lines there stay
            lines.write(gap + "".join(new))
    said = f"bank rate: {len(new)} changes written from the overnight rate"
    if odd:
        return f"{said}; not within {FURTHEST} of a quarter, not written: {', '.join(odd)}", True
    return said, False


def roll(root: Path, now: datetime) -> tuple[str, bool]:
    """The night's step, in words, and whether it was a miss."""
    try:
        return _added(root, now)
    except (ValueError, KeyError, IndexError, ArithmeticError, OSError, sqlite3.Error) as why:
        return f"bank rate: could not be read or written: {why!r}", True
