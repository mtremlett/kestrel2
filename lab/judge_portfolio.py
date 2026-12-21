"""judge_portfolio - EVERY STRATEGY ON PAPER JUDGED AS ONE, `python -m lab.judge_portfolio` (his
21 Dec "market rung on the whole portfolio", RB-407): what each holds, averaged into one account,
asked every rung the board asks, the market rung with them, by the board's own hands and as one try.

It is told and nothing more. A strategy the market rung refuses alone is not let in because the
others carry it: with that stop waived, 145 of 200 planted strategies that only ride the market got
in (DECISIONS, RB-384), and his ruling holds only while no strategy with no edge does."""

from __future__ import annotations

import os
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from datetime import date
from pathlib import Path

import numpy as np

from desk.lines import TAG, Line
from desk.store import Bar
from lab import (
    history_bars,
    judge_board,
    judge_catalogue,
    judge_counted,
    judge_strategies,
    judge_trial,
)
from lab.judge_strategies import THE_FOUR, Grid

PORTFOLIO = "the whole paper portfolio"  #: the name its holdings are asked under, no strategy's


def together(decided: Mapping[str, Grid]) -> Grid:
    """The strategies' decisions as one account, an equal part to each, rounded down: so it never
    holds more of a line than they do between them, nor more than the account."""
    if not decided:
        raise ValueError("no strategy is on paper, so there is no portfolio to judge")
    if len({grid.shape for grid in decided.values()}) > 1:
        sizes = ", ".join(f"{name} {grid.shape}" for name, grid in decided.items())
        raise ValueError(f"the strategies' days or funds do not line up: {sizes}")
    return np.asarray(sum(decided.values()) // len(decided), dtype=np.int64)


def judged(
    decided: Mapping[str, Grid], closes: Grid, days: tuple[date, ...]
) -> judge_board.Answered:
    """The board's one answer for the whole portfolio, one try made."""
    judge_strategies.register(PORTFOLIO, closes, together(decided))
    return judge_board.asked_whole(PORTFOLIO, closes, days)


def main(data: Path, door: Callable[[Line], Sequence[Bar]]) -> int:
    """Judge what is on paper now on the funds' prices with dividends in, and print the answer."""
    names = judge_trial.passed(data) + judge_trial.on_trial(data)
    if not names:
        sys.stdout.write("PORTFOLIO: no strategy is on paper, nothing to judge\n")
        return 0
    lines = [replace(fund, symbol=fund.symbol + TAG) for fund in judge_board.funds()]
    read = [list(door(line)) for line in lines]
    start = max(bars[0].day for bars in read)
    whole = [[b for b in bars if b.day >= start] for bars in read]
    closes = judge_board._whole({ln.symbol: b for ln, b in zip(lines, whole, strict=True)}, lines)
    decided = {
        n: THE_FOUR[n](closes) if n in THE_FOUR else judge_catalogue.decided(n, whole)
        for n in names
    }
    got = judged(decided, closes, tuple(b.day for b in whole[0]))
    ladder = judge_counted.standing(data)
    got = got if ladder.proven else got.unproven()
    sys.stdout.write(f"PORTFOLIO of {', '.join(names)}{ladder.words()}{got.words()}\n")
    return 0


if __name__ == "__main__":
    home = Path(os.environ["KESTREL2_DATA"])
    raise SystemExit(main(home, history_bars.reader(home)))
