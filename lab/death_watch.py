"""death_watch - EACH PAPER TRIAL BESIDE ITS OWN FOUR DEATH LINES, for the nightly note (RB-788).
A strategy's account is made from its own fills on the most money it had put in at once, day by
day from its first buy to its last sale, or to the last session while it holds. Its turnover is
over every session since the first buy, those in cash too, and over a full year at the least: a
young trial is told only for what it has traded already. It sells nothing, sends nothing and
moves no mark. All it writes is a stop: the hand-off (`judge_handoff`) asks `stopped`, and a
strategy once past a line is kept with its day and why, and no program lifts it.

What a strategy bought on its ticket, under `tickets.FRONT`, is an account of its own, stopped
past its ticket's fall line alone, read before costs: that line is made at one share a line, wholly
invested, in the dollar prices the strategy was judged in. NOT JUDGED, and named
(`unjudged`): its cost, for one share of a London twin costs up to two thirds of itself and the
line was made at the United States funds' prices; its turnover, for the first buy alone is a
year's; and its likeness to the index, which a sound strategy passes by chance in its first month
about four times in ten, asked every night.

The note also names for review an account whose last sixty sessions fell outside the range its own
history predicts, below or above; no range stops anything."""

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


def _checked(door: Door, lines: Iterable[Line], first: date, end: date) -> None:
    """Refuses a line whose price jumped while held, or into the first day, as no market moves it
    and no record explains: a stop is for good, so none is made on such a price."""
    for line in lines:
        bars = [b for b in getattr(door, "traded", door)(line) if b.day <= end]
        kept = bars[max(sum(b.day < first for b in bars) - 1, 0) :]  #: and the close before it
        days, pence = [b.day for b in kept], [float(b.close * 100) for b in kept]
        if got := jump(line.symbol, days, pence, held=True):
            raise ValueError(f"{line.symbol} {got}")


def record(root: Path, fills: Sequence[Fill], door: Door) -> kill_board.Record:
    """The paper account of these fills as the four lines read it; no fills is refused. A ticket's
    costs are left out of its account, so its fall is its prices' alone."""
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
        paid = Decimal(0) if _on_ticket(fill) else fee.total
        out += (value if fill.quantity > 0 else -value) + paid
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
    _checked(door, [lines[symbol] for symbol in held], first, end)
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
        closes=[float(most), *since],  #: the first buy's own cost is part of the fall
        costs=costs,
        yearly_turnover=float(traded) / float(np.mean(since)) / max(len(since) / YEAR, 1),
        moves=(values[1:] / values[:-1] - 1).tolist(),
        index_moves=(fund[1:] / fund[:-1] - 1).tolist(),
    )


def _ranged(name: str, ticket: bool, span: kill_board.Range | None, closes: Sequence[float]) -> str:
    """What the note says of an account's last sessions beside its predicted range: empty inside it,
    or with too few sessions."""
    sessions = span.sessions if span else kill_board.RANGE_SESSIONS
    if len(closes) <= sessions:
        return ""
    whose = "its ticket's buys" if ticket else "its account"
    if span is None:
        return f"{name}: no predicted range kept for {whose} over {sessions} sessions"
    gain = closes[-1] / closes[-1 - sessions] - 1
    if span.low <= gain <= span.high:
        return ""
    return (
        f"{name}: for review: {whose} made {gain:+.1%} over its last {sessions} sessions, outside "
        f"its predicted range {span.low:+.1%} to {span.high:+.1%} (about one stretch in ten falls "
        "outside by chance)"
    )


def _against(
    root: Path, name: str, fills: Sequence[Fill], door: Door
) -> tuple[list[str] | None, str]:
    """Each line the strategy broke, or None when it has no lines kept, a ticket's fall alone; and
    the words on its range."""
    board = kill_board.kept(root, name)
    ticket = any(_on_ticket(f) for f in fills)
    if board is None:
        got = batch.attempt(partial(record, root, fills, door))
        return None, "" if isinstance(got, Exception) else _ranged(name, ticket, None, got.closes)
    if (fall := board.ticket if ticket else board.fall) is None:
        raise ValueError("no fall line at one share kept for it")
    lines = kill_board.DeathFile(name, fall.written, fall, board.cost, board.turnover, board.index)
    paper = record(root, fills, door)
    said = _ranged(name, ticket, board.ticket_range if ticket else board.range, paper.closes)
    if ticket:
        paper = replace(paper, costs=[], yearly_turnover=0.0, moves=[], index_moves=[])
    return list(kill_board.lines_broken(lines, paper)), said


def _bought(
    root: Path, names: Iterable[str], door: Door
) -> Iterator[tuple[str, bool, tuple[list[str] | None, str] | Exception]]:
    """THE ONE READING: each named strategy that has bought on paper, against its own lines;
    one's fault is given as its own and ends no other's. Its tickets' buys are an account apart,
    so that its other buys keep all four lines; the flag says which."""
    for name in sorted(names):
        for ticket in (False, True):
            fills = [f for f in filled(root, name) if _on_ticket(f) is ticket]
            if any(f.quantity > 0 for f in fills):
                got = batch.attempt(partial(_against, root, name, fills, door))
                yield name, ticket, got


def ticket_buyers(root: Path, names: Iterable[str]) -> list[str]:
    """Each named strategy that has bought on its own ticket."""
    bought = {strategy_of(f.order_id) for f in book.fills(root) if f.quantity > 0}
    return [n for n in sorted(names) if tickets.FRONT + tickets.said(n) in bought]


def unjudged(root: Path, names: Iterable[str]) -> list[str]:
    """Each named strategy that bought on its own ticket, said so, with what stops those buys and
    what is not judged."""
    return [
        f"{name}: bought on its ticket: its fall line at one share stops those buys, read before "
        "costs and made in the dollar prices it was judged on, so the pound's own move is not in "
        "it; their cost, turnover and likeness to the index are not judged"
        for name in ticket_buyers(root, names)
    ]


def told(root: Path, names: Iterable[str], door: Door) -> list[str]:
    """What the nightly note says of each: a line broken, no lines kept, or why not judged."""
    names = tuple(names)
    said = unjudged(root, names)
    for name, _, got in _bought(root, names, door):
        if isinstance(got, Exception):
            said.append(f"{name}: not set beside its death lines: {got}")
            continue
        broken, ranged = got
        if broken is None:
            said.append(f"{name}: no death lines kept for it, so its paper trial is not judged")
        else:
            said.extend(broken)
        said.extend([ranged] if ranged else [])
    return list(dict.fromkeys(said))  #: its two accounts may say the same


def stopped(
    root: Path, names: Iterable[str], door: Door, day: date
) -> tuple[dict[str, str], dict[str, str], dict[str, str]]:
    """Every strategy stopped, tonight or before, with the words of its stop; each whose other buys
    could not be judged tonight, with why; and each whose tickets' buys could not. A stop is kept
    on `day` and never read again."""
    file = root / DEATH_STOPS
    kept: dict[str, dict[str, str]] = {}
    if file.exists():
        kept = json.loads(file.read_text(encoding="utf-8"))  # bounded: a row a stop
    unread, doubted = dict[str, str](), dict[str, str]()
    for name, ticket, got in _bought(root, set(names) - set(kept), door):
        if isinstance(got, Exception) and ticket:
            doubted[name] = f"nothing bought, its ticket's buys not set beside their line: {got}"
        elif isinstance(got, Exception):
            unread[name] = f"not stopped, not set beside its death lines: {got}"
        elif got[0]:  #: the broken lines alone: a range stops nothing
            kept[name] = {"day": day.isoformat(), "why": "; ".join(got[0])}
            _keep(file, json.dumps(kept, indent=1))
    stops = {n: f"stopped on {k['day']}: {k['why']}" for n, k in kept.items()}
    return stops, unread, doubted
