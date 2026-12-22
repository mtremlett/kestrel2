"""A trawl winner's own trades: made again from its line's stored prices as its cell made them,
or read back from the row its pass kept in the line's journal."""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from datetime import date
from pathlib import Path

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


def trades_of(winner: Winner, kept: Path, code: str) -> tuple[cell.Trade, ...]:
    """The winner's trades as its pass kept them under code (the board's), its rule's own row on
    its line's journal; a row of other code, a failed row or a line with nothing kept is refused."""
    symbol, venue = winner.line.rsplit(".", 1)
    journal = kept / venue / f"{symbol}.jsonl"  #: where `sweep.journal` keeps it
    if not journal.exists():
        raise ValueError(f"{winner.line}: nothing kept for {winner.rule} in {journal}")
    with journal.open(encoding="utf-8") as lines:
        rows = [json.loads(line) for line in lines if line.endswith("\n")]
    mine = [r for r in rows if r["cell"][:3] == [winner.rule, symbol, venue] and r["code"] == code]
    if not mine:
        raise ValueError(f"{winner.line}: {winner.rule} has no result kept under code {code!r}")
    last, said = mine[-1], f"{winner.line}: {winner.rule}"
    if "error" in last:
        raise ValueError(f"{said} failed under code {code!r}: {last['error']}")
    return tuple(cell.Trade(_day(b), s and _day(s)) for b, s in last["trades"])


_day = date.fromisoformat
