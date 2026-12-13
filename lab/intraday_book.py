"""intraday_book - a short-term rule's trades on every line, pooled into one first-rung verdict
and one book of dated pounds (LAD-01). No threshold, rung or cost rule is written here: the
verdict is `rung.verdict`'s, the pooling `basket.pool`'s, the costs the trades' own."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from datetime import date
from decimal import Decimal

from desk.lines import Line
from desk.spans import FIVE
from lab import cell, rung
from lab.cell import Cell, Key
from lab.rung import Priced, Verdict


def verdict(
    rule: str, line: Line, trades: tuple[Priced, ...], first: date, last: date, data: str
) -> Verdict:
    """One line's priced trades of an intraday rule as a first-rung verdict, on five-minute bars."""
    return rung.verdict(Key(Cell(rule, line, first, last, span=FIVE), cell.LOADED, data), trades)


def days(verdicts: Sequence[Verdict]) -> dict[date, Decimal]:
    """Each day's pounds, earliest first: received less paid less every cost, summed over every
    trade of every line that day. A trade held past its day is refused by name: a book flat each
    night has no overnight gap."""
    book: defaultdict[date, Decimal] = defaultdict(Decimal)
    for one in verdicts:
        for p in one.trades:
            if p.held[0] != p.held[1]:
                where = f"{one.key.cell.strategy} on {one.key.cell.line.symbol}"
                raise ValueError(f"{where}: a trade held {p.held[0]} to {p.held[1]} is overnight")
            book[p.held[0]] += p.received - p.paid - p.costs.total
    return dict(sorted(book.items()))
