"""trawl_judged - each winner of the wide search given the new ladder's answer, made from the
trades its search really kept and its line's stored prices; a winner that cannot be read is named
with its line and row, and every other winner is still judged."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import NamedTuple

import numpy as np
from numpy.typing import NDArray

from desk import bars as database
from desk import lines
from desk.store import Bar
from lab import (
    judge,
    judge_board_crash,
    judge_book,
    judge_crash,
    judge_final,
    judge_tries,
    sweep,
    trawl_trades,
)
from lab.cell import LOADED, Trade
from lab.judge_planted import PlantedMarket
from lab.judge_trawl import SURVIVAL_DRAW, Judged
from lab.ladder_set_trawl import winners
from lab.trawl_board import TICKER


class Answers(NamedTuple):
    """The winners judged, and each one unread by `line/row` with the reason."""

    judged: tuple[Judged, ...]
    unread: dict[str, str]


def _weights(bars: Sequence[Bar], trades: Sequence[Trade]) -> NDArray[np.int64]:
    """The whole stake on each stored day a trade holds: from its buy day up to its sale day."""
    held = [
        any(t.bought <= b.day and (t.sold is None or b.day < t.sold) for t in trades) for b in bars
    ]
    return np.where(held, judge_book.TAKEN, 0).astype(np.int64)[:, None]


def _market(
    bars: Sequence[Bar], trades: Sequence[Trade]
) -> tuple[PlantedMarket, list[judge_crash.Crash]]:
    """The winner's book: its stored days, held on its own trades, and the crashes of those days."""
    closes = np.array([[int(b.close * 100)] for b in bars], dtype=np.int64)
    weights = _weights(bars, trades)
    book = judge_book.run(closes, weights, judge.CAPITAL, judge_book.Costs())
    crashes = judge_board_crash.named(tuple(b.day for b in bars))
    return PlantedMarket(closes, weights, book), crashes


def judged(home: Path, kept: Path) -> Answers:
    """Every winner on the board in `home`, judged at its own tries' luck mark on its own kept
    trades (the pass's journals in `kept`) over its line's stored days."""
    read = sweep.reader(home / database.LIVE)
    done: list[Judged] = []
    unread: dict[str, str] = {}
    for won in winners(home):
        name = f"{won.line}/{won.row}"
        try:
            if won.kind != TICKER or won.lines != 1:
                raise ValueError(f"pooled over {won.lines} lines, not one line's own")
            symbol, _, venue = won.line.rpartition(".")
            bars = read(lines.held(venue, symbol))
            if not bars:
                raise ValueError("the store holds no daily prices")
            trades = trawl_trades.trades_of(won, kept, LOADED)
            market, crashes = _market(bars, trades)
        except (ValueError, LookupError, OSError) as err:
            unread[name] = f"{won.line} {won.row}: {err}"
            continue
        final = judge_final.answer(market, crashes, SURVIVAL_DRAW, won.trials)
        done.append(Judged(won.line, won.row, judge_tries.mark(won.trials), final))
    return Answers(tuple(done), unread)
