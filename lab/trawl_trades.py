"""A trawl winner's own trades, made again from its line's stored prices as its cell made them."""

from __future__ import annotations

from collections.abc import Callable, Sequence

from desk.lines import Line
from desk.store import Bar
from lab import cell, trawl
from lab.trawl_board import Winner


def trades(
    winner: Winner, held: Sequence[Line], read: Callable[[Line], Sequence[Bar]]
) -> tuple[cell.Trade, ...]:
    """The winner's trades over its line's whole stored history; a line not held is refused."""
    line = next((one for one in held if trawl.named(one) == winner.line), None)
    if line is None:
        raise ValueError(f"{winner.rule}: its line {winner.line} is not held by the store")
    bars = read(line)
    whole = cell.Cell(winner.rule, line, bars[0].day, bars[-1].day)
    return tuple(cell.run(whole, bars).trades)
