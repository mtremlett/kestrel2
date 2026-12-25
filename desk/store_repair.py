"""store_repair - a stretch of a line's daily bars spliced from two bases (O757: EWU, DBC, SGLN)
read again from one source, through the one writer, keeping each row it replaces first."""

from __future__ import annotations

import os
import sys
from collections.abc import Callable, Iterable, Sequence
from contextlib import closing, suppress
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

from desk import bars, history, paper
from desk.bars_form import HOLDING, same
from desk.lines import POLLED_LINES, POUND, Line
from desk.store import Bar, Refused


@dataclass(frozen=True)
class Repaired:
    """What a repair did, or a trial would: each day changed, old close and new; each withdrawn."""

    changed: tuple[tuple[date, Decimal, Decimal], ...]
    unavailable: tuple[date, ...]
    dollars: tuple[date, ...] = ()  #: withdrawn as wrong-currency days, not counted as silent


MOST_SILENT = 5
SPLICE_GAP = Decimal("0.25")  #: a join whose price moves more than this fraction is a splice
OLD_DESK = "old desk"  #: every source the old desk's stores gave starts so


def spliced(store: Path, line: Line) -> tuple[tuple[date, date], ...]:
    """Each stretch, first old row to last, of a line's daily bars where the old desk's rows lie
    among another source's, or end beside a traded row more than a quarter away in price. A clean
    join, or one source alone, names none. Nothing is changed by asking."""
    key = (line.venue, line.symbol, bars.DAILY, 0, date.max.toordinal())
    with closing(bars.opened(bars.files(store)[bars.DAILY], reader=True)) as one:
        rows = sorted(one.execute(HOLDING, key))
    runs: list[list[int]] = []  #: each run of old rows, as indexes into rows
    for at, row in enumerate(rows):
        if row[6].startswith(OLD_DESK):
            if runs and runs[-1][-1] == at - 1:
                runs[-1].append(at)
            else:
                runs.append([at])
    if len(runs) > 1:
        return ((date.fromordinal(rows[runs[0][0]][0]), date.fromordinal(rows[runs[-1][-1]][0])),)

    def far(old: int, near: int) -> bool:
        """Whether the traded row at `near` stands over a quarter from the old close at `old`."""
        return 0 <= near < len(rows) and abs(Decimal(rows[near][4]) - Decimal(rows[old][4])) > (
            SPLICE_GAP * Decimal(rows[old][4])
        )

    return tuple(
        (date.fromordinal(rows[run[0]][0]), date.fromordinal(rows[run[-1]][0]))
        for run in runs
        if far(run[0], run[0] - 1) or far(run[-1], run[-1] + 1)
    )


class _Trial(Exception):
    """The end of a trial: raised so the round lands nothing."""


def _refuse(line: Line, days: Iterable[date], why: str) -> ValueError:
    """The refusal naming the line and its days; nothing was repaired."""
    return ValueError(
        f"{line.symbol} on {line.venue}: {', '.join(map(str, days))} {why}: nothing repaired"
    )


def _dollars(
    line: Line, held: dict[date, tuple[Any, ...]], given: list[Bar], rates: dict[date, Decimal]
) -> list[date]:
    """The silent days of a pound line kept in dollars: a kept close that, divided by the day's
    pound rate, stands within SPLICE_GAP of an answered neighbour while the close itself does
    not; none for any other line, and none for a day without a rate."""
    if line.currency != "GBP" or not given:
        return []
    found: list[date] = []
    for day in sorted(set(held) - {bar.day for bar in given}):
        rate = rates.get(day, Decimal(0))
        near = min(given, key=lambda bar: abs((bar.day - day).days)).close
        close = Decimal(held[day][3])
        if rate > 0 and abs(close / rate - near) <= SPLICE_GAP * near < abs(close - near):
            found.append(day)
    return found


def repair(
    store: Path,
    line: Line,
    first: date,
    last: date,
    answers: Iterable[Bar],
    source: bars.Source = bars.Source.IBKR,
    dry: bool = False,
    rates: dict[date, Decimal] | None = None,
) -> Repaired:
    """The stretch first to last of a line's daily bars made the source's answers, in one round:
    an answered day takes its bar, the old row kept (bars.Round.daily); another source's day left
    unanswered is withdrawn, more than MOST_SILENT of them refused by name; a pound line's day kept
    in dollars (its close over the day's `rates`, else the stored pound's, fits a neighbour) is
    withdrawn as such and not counted silent. An answer outside the
    stretch or refused by the writer lands nothing; `dry` tells all and lands nothing."""
    given = list(answers)
    outside = sorted(bar.day for bar in given if not first <= bar.day <= last)
    if outside or first > last:
        raise _refuse(line, outside or [first], f"outside {first} to {last}")
    days = {bar.day for bar in given}
    with suppress(_Trial), bars.writing(store, source) as round_:
        before = round_.held(line, first, last)
        silent = {d: row for d, row in before.items() if d not in days and row[5] != source.value}
        if rates is None:
            held = round_.held(POUND, first, last)
            rates = {d: Decimal(row[3]) for d, row in held.items()}
        dollars = _dollars(line, silent, given, rates)
        gone = sorted(set(silent) - days)
        if len(gone) - len(dollars) > MOST_SILENT:
            raise _refuse(line, sorted(set(gone) - set(dollars)), "unanswered")
        round_.daily(line, given, withdrawn=gone)
        after = round_.held(line, first, last)
        refused = sorted(d for d in days if d not in after or after[d][5] != source.value)
        if refused:
            raise _refuse(line, refused, "refused")
        moved = (d for d in sorted(before) if not same(before[d][:5], after[d][:5]))
        told = tuple((d, Decimal(before[d][3]), Decimal(after[d][3])) for d in moved)
        if dry:
            raise _Trial
    return Repaired(told, tuple(set(gone) - set(dollars)), tuple(dollars))


Ask = Callable[[Line, date, date], Sequence[Bar]]  #: the source's bars of a line, first to last day


def _broker(home: Path, now: datetime) -> Ask:
    """The broker's daily bars of a stretch, in the line's currency; a refusal is an error."""
    door = paper.Door(history.CLIENT)

    def ask(line: Line, first: date, last: date) -> Sequence[Bar]:
        got = history.gather((line,), last + timedelta(1), first, now)
        answer = history.priced(home, now, got, door)[line]
        if isinstance(answer, Refused):
            raise ValueError(f"{line.symbol}: the broker refused: {answer.reason}")
        return answer

    return ask


def main(store: Path, argv: Sequence[str], ask: Ask) -> int:
    """`SYMBOL FIRST LAST [WRITE]`: the stretch asked of the source and each day it would change
    printed with its old and new close; written only when told WRITE. 1 on an unknown line (before
    anything is asked), an empty answer or a refusal, the store unchanged."""
    if len(argv) not in (3, 4) or (len(argv) == 4 and argv[3] != "WRITE"):
        sys.stderr.write("USAGE: SYMBOL FIRST LAST [WRITE]\n")
        return 1
    lines = {line.symbol: line for line in POLLED_LINES}
    if argv[0] not in lines:
        sys.stderr.write(f"UNKNOWN SYMBOL: {argv[0]} is not a line the keeper polls\n")
        return 1
    line, first, last = lines[argv[0]], date.fromisoformat(argv[1]), date.fromisoformat(argv[2])
    try:
        answers = list(ask(line, first, last))
        if not answers:
            raise ValueError(f"{line.symbol}: the source answered no day from {first} to {last}")
        done = repair(store, line, first, last, answers, dry=len(argv) == 3)
    except (ValueError, OSError, history.Busy) as err:
        sys.stderr.write(f"NOT REPAIRED: {err}\n")
        return 1
    verb = "CHANGED" if len(argv) == 4 else "WOULD CHANGE"
    for day, was, now in done.changed:
        sys.stdout.write(f"{verb} {line.symbol} {day}: {was} -> {now}\n")
    sys.stdout.write("".join(f"WITHDRAWN {line.symbol} {day}\n" for day in done.unavailable))
    return 0


if __name__ == "__main__":
    home = Path(os.environ["KESTREL2_DATA"])
    at = datetime.now(UTC)
    sys.exit(main(home / bars.LIVE, sys.argv[1:], _broker(home, at)))
