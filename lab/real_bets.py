"""real_bets - HOW MANY DIFFERENT BETS a pot of books really holds, today and in a crash

Real bets are the number of books over one plus, for each book after the first, the average
correlation of every pair's daily returns over all the days given. An average under nothing counts
as nothing, so real bets are never more than the books. In a crash books move together, so the same
sum is made with the average at `CRASH`, or at today's when that is higher. It is told, never a
vote.

`night` counts them for the paper book itself (RB-790): each strategy of the desk's own side that
holds shares, its holding now valued in pounds at its closes over the last year of sessions. A
strategy that cannot be read is named and the file before stands."""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from collections.abc import Mapping
from datetime import date, timedelta
from functools import partial
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from desk import book, tickets
from desk.book_parts import pounds_per
from desk.lines import POLLED_LINES
from desk.orders import strategy_of
from lab import batch
from lab.judge_fresh import Door
from lab.verdict_parts import _keep
from lab.worlds import YEAR

CRASH = 0.70  #: the least average correlation a crash is counted at


def real_bets(books: Mapping[str, NDArray[np.float64]]) -> tuple[float, float]:
    """The real bets of `books` (daily returns by name) today and in a crash."""
    for name, days in books.items():
        if np.ptp(days) == 0:
            raise ValueError(f"the book {name} never moves, so it has no correlation")
    count = len(books)
    average = 0.0
    if count > 1:
        pairs = np.corrcoef(np.array(list(books.values())))[np.triu_indices(count, 1)]
        average = max(float(pairs.mean()), 0.0)
    today, crash = (count / (1 + (count - 1) * rho) for rho in (average, max(average, CRASH)))
    return today, crash


PAPER_BETS = "paper_bets.json"  #: in the desk's own folder, for the weekly message
OLD_CLOSE = timedelta(days=7)  #: a last close older than this is none to read (a holiday is not)


def _holdings(root: Path) -> dict[str, dict[str, int]]:
    """The shares each strategy holds of each line, by the fills of the desk's own side, a ticket's
    with its strategy's. A sale takes its own strategy's shares first, then the others' (go
    flat)."""
    held: defaultdict[str, Counter[str]] = defaultdict(Counter)
    for fill in book.fills(root):
        if book.kind(fill.order_id) != "desk":
            continue
        own = strategy_of(fill.order_id).removeprefix(tickets.FRONT)
        whose, left = held[fill.symbol], -fill.quantity
        if fill.quantity > 0:
            whose[own] += fill.quantity
            continue
        for name in sorted(whose, key=lambda n: n != own):
            took = min(left, whose[name])
            whose[name] -= took
            left -= took
    out: defaultdict[str, dict[str, int]] = defaultdict(dict)
    for symbol, whose in held.items():
        for name, shares in whose.items():
            if shares > 0:
                out[name][symbol] = shares
    return dict(out)


def _worth(root: Path, shares: Mapping[str, int], door: Door, day: date) -> dict[date, float]:
    """The holding's pounds at each close to `day` that all its lines have; ValueError where a line
    has no close or rate to read."""
    lines = {line.symbol: line for line in POLLED_LINES}
    rate, each = pounds_per(root), list[dict[date, float]]()
    for symbol, count in shares.items():
        if (line := lines.get(symbol)) is None:
            raise ValueError(f"{symbol} is not a line the desk knows")
        closes = sorted((b.day, b.close) for b in door(line) if b.day <= day)
        if not closes or day - closes[-1][0] > OLD_CLOSE:
            raise ValueError(f"{symbol} has no close to read up to {day}")
        home = line.currency == "GBP"
        each.append(
            {
                d: count * float(c if home else c * rate(line.currency, d))
                for d, c in closes[-YEAR - 1 :]
            }
        )
    return {d: sum(x[d] for x in each) for d in set.intersection(*(set(x) for x in each))}


def night(root: Path, door: Door, day: date) -> list[str]:
    """Count the different bets paper holds and keep them in `PAPER_BETS`; what to say of it.
    Where a strategy cannot be read, or never moves, it is named and the file is left as it was."""
    got = {
        name: batch.attempt(partial(_worth, root, shares, door, day))
        for name, shares in _holdings(root).items()
    }
    failed = [f"{n}: no count of bets, {e}" for n, e in got.items() if isinstance(e, Exception)]
    if failed:
        return failed
    worth = {n: w for n, w in got.items() if not isinstance(w, Exception)}
    days = sorted(set.intersection(*(set(w) for w in worth.values()))) if worth else []
    if worth and len(days) <= YEAR:
        return [f"paper book: no count of bets, {len(days)} sessions shared, not {YEAR + 1}"]
    values = {n: np.array([w[d] for d in days[-YEAR - 1 :]]) for n, w in worth.items()}
    moves = {n: np.diff(v) / v[:-1] for n, v in values.items()}
    if still := [
        f"{n}: no count of bets, it never moves" for n, m in moves.items() if not np.ptp(m)
    ]:
        return still
    today, crash = real_bets(moves) if moves else (0.0, 0.0)
    kept = {"day": day.isoformat(), "strategies": len(moves), "today": today, "crash": crash}
    _keep(root / PAPER_BETS, json.dumps(kept))
    if not moves:
        return ["paper holds nothing: no different bets, kept as nought"]
    said = f"{today:.2f} different bets among {len(moves)} strategies holding shares"
    return [f"paper book: {said}, {crash:.2f} in a crash"]
