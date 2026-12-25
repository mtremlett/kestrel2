"""store_repair - a stretch of a line's daily bars spliced from two bases (O757: EWU, DBC, SGLN)
read again from one source, through the one writer, keeping each row it replaces first."""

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
    """What a repair did, or a trial would: each day changed, old close and new; each withdrawn."""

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
    an answered day takes its bar, the old row kept (bars.Round.daily); another source's day left
    unanswered is withdrawn, more than MOST_SILENT of them refused by name. An answer outside the
    stretch or refused by the writer lands nothing; `dry` tells all and lands nothing."""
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
