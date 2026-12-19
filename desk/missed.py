"""THE SIGNALS THE DESK DID NOT TAKE (R-PAPER-41, MSG-13): each signal of a day whose chain
filled nothing under a blocker, with what its line did after, so the week can name a missed
winner. Data in, data out: it reads the kept chains and the archive, says and writes nothing."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path

from desk import book
from desk.halt import Blocker
from desk.lines import Line
from desk.store import Bar
from desk.store_parts import upto as _upto


@dataclass(frozen=True)
class Missed:
    """One signal not taken: its chain's id and signal, the blocker that stood in its way, its
    line's close when decided and at the later day, and the move between them in percent."""

    order_id: str
    strategy: str
    symbol: str
    session: date
    blocker: Blocker
    then: Decimal
    later: Decimal
    move: Decimal  #: percent, (later - then) / then x 100


def _refused(root: Path, days: Sequence[date]) -> tuple[book.Link, ...]:
    """Each signal of those days that filled nothing under a blocker, oldest first."""
    return tuple(
        k
        for k in book.chains(root)
        if k.session in days and k.filled == 0 and k.blocker in Blocker.__members__
    )


def missed(
    root: Path, day: date, archive: Mapping[Line, Sequence[Bar]], upto: date
) -> tuple[Missed, ...]:
    """Each signal of day the desk did not take, oldest first, with its line's close at upto
    (its last bar on or before it); a line with no bar after the signal's session is left out."""
    closes = {
        line.symbol: bars[n - 1].close
        for line, bars in archive.items()
        if (n := _upto(bars, upto)) and bars[n - 1].day > day
    }
    return tuple(
        Missed(
            k.order_id,
            k.strategy,
            k.symbol,
            k.session,
            Blocker[k.blocker],
            k.bar_close,
            closes[k.symbol],
            (closes[k.symbol] - k.bar_close) / k.bar_close * 100,
        )
        for k in _refused(root, (day,))
        if k.symbol in closes
    )


def by_rule(
    root: Path, days: Sequence[date], archive: Mapping[Line, Sequence[Bar]], upto: date
) -> tuple[str, ...]:
    """One line for each rule that refused a signal of those days, in Blocker's order: how many
    it refused and their lines' average move to upto, saying how many had a later bar to measure
    where not all did. UNREAD fired on missing data, so it is named a data fault. It only
    measures."""
    refused = Counter(Blocker[k.blocker] for k in _refused(root, days))
    moves = [m for day in days for m in missed(root, day, archive, upto)]
    told = []
    for rule in (b for b in Blocker if b in refused):
        known = [m.move for m in moves if m.blocker is rule]
        name = f"{rule.name} (a data fault)" if rule is Blocker.UNREAD else rule.name
        then = "no later bar to measure"
        if known:
            then = f"their lines then moved {sum(known) / len(known):+.1f}%"
            if len(known) < refused[rule]:
                then += f" ({len(known)} of {refused[rule]} measured)"
        told.append(f"{name}: {refused[rule]} refused, {then}")
    return tuple(told)
