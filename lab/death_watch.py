"""death_watch - EACH PAPER TRIAL BESIDE ITS OWN FOUR DEATH LINES, for the nightly note (RB-788).
A strategy's account is made from its own fills on the most money it had put in at once, day by
day from its first buy to its last sale, or to the last session while it holds. Its turnover is
over every session since the first buy, those in cash too, and over a full year at the least: a
young trial is told only for what it has traded already. It only reads and says: it sells nothing,
sends nothing, writes nothing and moves no mark."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from dataclasses import replace
from datetime import date
from decimal import Decimal
from functools import cache, partial
from pathlib import Path

import numpy as np

from desk import book, venues
from desk.book_fills import _priced
from desk.broker import Fill
from desk.lines import TAG, TRADED, Line
from desk.orders import strategy_of
from desk.store import Bar
from lab import batch, judge_board, kill_board
from lab.worlds import YEAR

Door = Callable[[Line], Sequence[Bar]]
Closes = Callable[[Line, date], Decimal]


def filled(root: Path, name: str) -> list[Fill]:
    """The strategy's own fills; an order's id carries its name with spaces for dashes."""
    said = name.replace("-", " ")
    return [f for f in book.fills(root) if strategy_of(f.order_id) == said]


def _closes(door: Door) -> Closes:
    """A line's close on a day: the one before when its exchange was shut, refused by the date when
    it was open and there is none."""
    traded = getattr(door, "traded", door)  #: a fill's price is as traded, never adjusted

    @cache
    def read(line: Line) -> dict[date, Decimal]:
        way = traded if line in TRADED else door  #: the index is read with dividends in
        return {b.day: b.close for b in way(line)}

    def close(line: Line, day: date) -> Decimal:
        held = read(line)
        if day in held:
            return held[day]
        earlier = [d for d in held if d < day]
        if venues.sessions(line.venue, day, day) or not earlier:
            raise ValueError(f"{line.symbol} has no close on {day}")
        return held[max(earlier)]

    return close


def record(root: Path, fills: Sequence[Fill], door: Door) -> kill_board.Record:
    """The paper account of these fills as the four lines read it; no fills is refused."""
    if not fills:
        raise ValueError("no fill: there is no paper account")
    lines = {line.symbol: line for line in TRADED}
    pounds, rate = _priced(root, TRADED, fills), book.pounds_per(root)
    out, most, traded = Decimal(0), Decimal(0), Decimal(0)
    costs: list[float] = []
    moved: list[tuple[date, str, int, Decimal]] = []  #: day, line, shares, money put in so far
    for fill in sorted(fills, key=lambda f: f.day):
        if (priced := pounds(fill, abs(fill.quantity))) is None:
            raise ValueError(f"no rate kept for {fill.symbol} on {fill.day}")
        value, fee = priced
        out += (value if fill.quantity > 0 else -value) + fee.total
        most, traded = max(most, out), traded + value
        costs.append(float(fee.total / value))
        moved.append((fill.day, fill.symbol, fill.quantity, out))
    close, shares = _closes(door), judge_board.funds()[0]
    index = replace(shares, symbol=shares.symbol + TAG)
    first, last = moved[0][0], moved[-1][0]
    held = Counter[str]()
    for fill in fills:
        held[fill.symbol] += fill.quantity
    sessions = [b.day for b in door(index)]
    end = max([last, *sessions]) if any(held.values()) else last
    days = sorted({d for d in sessions if first <= d <= end} | {m[0] for m in moved})
    account = []
    for day in days:
        done = [m for m in moved if m[0] <= day]
        own = Counter[str]()
        for _, symbol, n, _ in done:
            own[symbol] += n
        worth = sum(
            (close(lines[s], day) * n * rate(lines[s].currency, day) for s, n in own.items() if n),
            Decimal(0),
        )
        account.append(float(most - done[-1][3] + worth))
    fund = np.array([float(close(index, day)) for day in days])
    values = np.array(account)
    since = account + account[-1:] * sum(d > days[-1] for d in sessions)  #: sold out, in cash
    return kill_board.Record(
        closes=[float(most), *account],  #: the first buy's own cost is part of the fall
        costs=costs,
        yearly_turnover=float(traded) / float(np.mean(since)) / max(len(since) / YEAR, 1),
        moves=(values[1:] / values[:-1] - 1).tolist(),
        index_moves=(fund[1:] / fund[:-1] - 1).tolist(),
    )


def _against(root: Path, name: str, fills: Sequence[Fill], door: Door) -> list[str]:
    """What the note says of one strategy: each line it broke, or that it has none kept."""
    board = kill_board.kept(root, name)
    if board is None:
        return [f"{name}: no death lines kept for it, so its paper trial is not judged"]
    lines = kill_board.DeathFile(
        name, board.fall.written, board.fall, board.cost, board.turnover, board.index
    )
    return list(kill_board.lines_broken(lines, record(root, fills, door)))


def told(root: Path, names: Iterable[str], door: Door) -> list[str]:
    """Each named strategy that has bought on paper, against its own lines; one's fault is said
    by its name and ends only its own."""
    said: list[str] = []
    for name in sorted(names):
        fills = filled(root, name)
        if not any(f.quantity > 0 for f in fills):
            continue
        got = batch.attempt(partial(_against, root, name, fills, door))
        if isinstance(got, Exception):
            said.append(f"{name}: not set beside its death lines: {got}")
        else:
            said.extend(got)
    return said
