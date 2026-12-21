"""A trawl winner's own trades, made again from its line's stored prices as its cell made them."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import date
from pathlib import Path

from desk.lines import Line
from desk.store import Bar
from lab import batch, cell, trawl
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


def trades_of(winner: Winner, kept: Path, code: str) -> tuple[cell.Trade, ...]:
    """The winner's trades as its search kept them for its rule on its line under `code`;
    a line with nothing kept, a result under other code and a failed one are refused by name."""
    symbol, _, venue = winner.line.rpartition(".")
    path = kept / venue / f"{symbol}.jsonl"
    who = f"{winner.line} {winner.rule} at code {code!r}"
    if not path.exists():
        raise ValueError(f"{who}: nothing kept for the line")
    mine = [one for one in batch.rows(path) if one["cell"][:2] == [winner.rule, symbol]]
    found = [one for one in mine if one["code"] == code]
    if not found:
        raise ValueError(f"{who}: no result kept under that code")
    if "error" in found[-1]:
        raise ValueError(f"{who}: its run failed: {found[-1]['error']}")
    return tuple(
        cell.Trade(date.fromisoformat(b), s and date.fromisoformat(s))
        for b, s in found[-1]["trades"]
    )
