"""store_repair - a stretch of a line's daily bars spliced from two bases read again from one
source (O757): the old desk's dividend-adjusted rows beside the broker's traded ones (EWU from
2005, DBC, SGLN in 2011) read by the judge as false falls and jumps. A fill never writes over a
held day; this does, through the store's one writer, keeping each row it replaces first."""

from __future__ import annotations

from collections.abc import Iterable
from contextlib import suppress
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path

from desk import bars
from desk.bars_form import same
from desk.lines import Line
from desk.store import Bar


@dataclass(frozen=True)
class Repaired:
    """What a repair did: each day it changed with its old and new close, and each day held in
    the stretch the source gave no answer for, withdrawn and never read."""

    changed: tuple[tuple[date, Decimal, Decimal], ...]
    unavailable: tuple[date, ...]


MOST_SILENT = 5


class _Trial(Exception):
    """The end of a trial: raised so the round lands nothing."""


def _refuse(line: Line, days: Iterable[date], why: str) -> ValueError:
    """The refusal naming the line and its days; nothing was repaired."""
    return ValueError(
        f"{line.symbol} on {line.venue}: {', '.join(map(str, days))} {why}: nothing repaired"
    )


def repair(
    store: Path,
    line: Line,
    first: date,
    last: date,
    answers: Iterable[Bar],
    source: bars.Source = bars.Source.IBKR,
    dry: bool = False,
) -> Repaired:
    """The stretch first to last of a line's daily bars made the source's answers, in one round:
    a held day it answers takes its bar, the old row kept in `correction` (bars.Round.daily); a
    held day of another source it does not answer is withdrawn. An answer outside the stretch,
    or one the writer will not let in (another unit, the broker's day), lands nothing. Run again
    with the same answers, it changes nothing and keeps nothing more. A source leaving more than
    MOST_SILENT held days unanswered is refused by name; `dry` tells all, lands nothing."""
    given = list(answers)
    outside = sorted(bar.day for bar in given if not first <= bar.day <= last)
    if outside or first > last:
        raise _refuse(line, outside or [first], f"outside {first} to {last}")
    days = {bar.day for bar in given}
    with suppress(_Trial), bars.writing(store, source) as round_:
        before = round_.held(line, first, last)
        gone = sorted(d for d, row in before.items() if d not in days and row[5] != source.value)
        if len(gone) > MOST_SILENT:
            raise _refuse(line, gone, "unanswered")
        round_.daily(line, given, withdrawn=gone)
        after = round_.held(line, first, last)
        refused = sorted(d for d in days if d not in after or after[d][5] != source.value)
        if refused:
            raise _refuse(line, refused, "refused")
        moved = (d for d in sorted(before) if not same(before[d][:5], after[d][:5]))
        told = tuple((d, Decimal(before[d][3]), Decimal(after[d][3])) for d in moved)
        if dry:
            raise _Trial
    return Repaired(told, tuple(gone))
