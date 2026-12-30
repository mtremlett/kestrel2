"""death_watch - EACH PAPER TRIAL BESIDE ITS OWN FOUR DEATH LINES, for the nightly note (RB-788).
A strategy's account is made from its own fills on the most money it had put in at once, day by
day from its first buy to its last sale, or to the last session while it holds. Its turnover is
over every session since the first buy, those in cash too, and over a full year at the least: a
young trial is told only for what it has traded already. It sells nothing, sends nothing and
moves no mark. All it writes is a stop: the hand-off (`judge_handoff`) asks `stopped`, and a
strategy once past a line is kept with its day and why, and no program lifts it.

A ticket's own buys, under `tickets.FRONT`, are the strategy's too. NOT YET JUDGED: what they cost
beside the cost line, which was made at the prices of the United States funds: one share of a
cheaper London twin costs a larger part of itself, so each such strategy is named (`uncosted`)."""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import replace
from datetime import date
from decimal import Decimal
from functools import cache, partial
from pathlib import Path

import numpy as np

from desk import book, tickets, venues
from desk.book_fills import _priced
from desk.broker import Fill
from desk.lines import TAG, TRADED, Line
from desk.orders import strategy_of
from desk.store import Bar
from lab import batch, judge_board, kill_board
from lab.judge_rung_command import jump
from lab.verdict_parts import _keep
from lab.worlds import YEAR

Door = Callable[[Line], Sequence[Bar]]
Closes = Callable[[Line, date], Decimal]
DEATH_STOPS = "death_stops.json"  #: in the desk's root: each stop, its day and why


def own(order_id: str, name: str) -> bool:
    """Whether an order is the strategy's: its id says the name with spaces for dashes, a ticket's
    behind the tickets' own front."""
    return strategy_of(order_id).removeprefix(tickets.FRONT) == tickets.said(name)


def _on_ticket(fill: Fill) -> bool:
    """Whether a judged strategy's ticket made the order."""
    return strategy_of(fill.order_id).startswith(tickets.FRONT)


def filled(root: Path, name: str) -> list[Fill]:
    """The strategy's own fills, a ticket's too."""
    return [f for f in book.fills(root) if own(f.order_id, name)]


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


def _checked(door: Door, line: Line, first: date, end: date) -> None:
    """Refuses a line whose price jumped while held, or into the first day, as no market moves it
    and no record explains: a stop is for good, so none is made on such a price."""
    bars = [b for b in getattr(door, "traded", door)(line) if b.day <= end]
    from_ = max(sum(b.day < first for b in bars) - 1, 0)  #: the close before the first day too
    held = bars[from_:]
    if got := jump(line.symbol, [b.day for b in held], [float(b.close * 100) for b in held]):
        raise ValueError(f"{line.symbol} {got}")


def record(root: Path, fills: Sequence[Fill], door: Door) -> kill_board.Record:
    """The paper account of these fills as the four lines read it; no fills is refused. A ticket's
    costs are in its account, never among the trades set beside the cost line (`uncosted`)."""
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
        if not _on_ticket(fill):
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
    for symbol in held:
        _checked(door, lines[symbol], first, end)
    days = sorted({d for d in sessions if first <= d <= end} | {m[0] for m in moved})
    account = []
    for day in days:
        done = [m for m in moved if m[0] <= day]
        now = Counter[str]()
        for _, symbol, n, _ in done:
            now[symbol] += n
        worth = sum(
            (close(lines[s], day) * n * rate(lines[s].currency, day) for s, n in now.items() if n),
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


def _against(root: Path, name: str, fills: Sequence[Fill], door: Door) -> list[str] | None:
    """Each line the strategy broke, or None when it has no lines kept."""
    board = kill_board.kept(root, name)
    if board is None:
        return None
    lines = kill_board.DeathFile(
        name, board.fall.written, board.fall, board.cost, board.turnover, board.index
    )
    return list(kill_board.lines_broken(lines, record(root, fills, door)))


def _bought(
    root: Path, names: Iterable[str], door: Door
) -> Iterator[tuple[str, list[str] | None | Exception]]:
    """THE ONE READING: each named strategy that has bought on paper, against its own lines;
    one's fault is given as its own and ends no other's."""
    for name in sorted(names):
        fills = filled(root, name)
        if any(f.quantity > 0 for f in fills):
            yield name, batch.attempt(partial(_against, root, name, fills, door))


def uncosted(root: Path, names: Iterable[str]) -> list[str]:
    """Each named strategy that bought on its own ticket, said so: what those buys cost is not yet
    set beside its cost line, so that line alone stops nothing."""
    bought = {strategy_of(f.order_id) for f in book.fills(root) if f.quantity > 0}
    return [
        f"{name}: bought on its ticket, and what that cost is not yet set beside its cost line, "
        "made at the prices of the United States funds: its other three lines stop it, not that one"
        for name in sorted(names)
        if tickets.FRONT + tickets.said(name) in bought
    ]


def told(root: Path, names: Iterable[str], door: Door) -> list[str]:
    """What the nightly note says of each: a line broken, no lines kept, or why not judged."""
    names = tuple(names)
    said = uncosted(root, names)
    for name, got in _bought(root, names, door):
        if isinstance(got, Exception):
            said.append(f"{name}: not set beside its death lines: {got}")
        elif got is None:
            said.append(f"{name}: no death lines kept for it, so its paper trial is not judged")
        else:
            said.extend(got)
    return said


def stopped(
    root: Path, names: Iterable[str], door: Door, day: date
) -> tuple[dict[str, str], dict[str, str]]:
    """Every strategy stopped, tonight or before, with the words of its stop; and each that could
    not be judged tonight, with why. A stop is kept on `day` and never read again."""
    file = root / DEATH_STOPS
    kept: dict[str, dict[str, str]] = {}
    if file.exists():
        kept = json.loads(file.read_text(encoding="utf-8"))  # bounded: a row a stop
    unread = dict[str, str]()
    for name, got in _bought(root, set(names) - set(kept), door):
        if isinstance(got, Exception):
            unread[name] = f"not stopped, not set beside its death lines: {got}"
        elif got:
            kept[name] = {"day": day.isoformat(), "why": "; ".join(got)}
            _keep(file, json.dumps(kept, indent=1))
    return {n: f"stopped on {k['day']}: {k['why']}" for n, k in kept.items()}, unread
