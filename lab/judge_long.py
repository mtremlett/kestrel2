"""judge_long - THE TEN-MONTH AVERAGE ON THE CENTURY OF MONTH-END US SHARES, at the board's mark.

The shares are held, all the account, the month after a month end over the average of the last
ten (the filed 210 sessions, 21 a month), else nothing. Costs are the board's. The figure is the
board's too: the book less the cash rate's gain over its widened error, idle money earning none.
Judged from the first month the average exists. Run: `python -m lab.judge_long`."""

from __future__ import annotations

import os
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from desk.lines import Line
from desk.store import Bar
from lab import history_bars, judge_book, judge_luck, judge_rung_luck, judge_strategies, judge_tries
from lab.judge_rung import BOOK_PENCE
from lab.longrun import FRENCH_CASH, FRENCH_SHARES

LOOK_BACK_MONTHS = judge_strategies.AVERAGE // 21  #: the filed look-back in month ends
TEN_MONTH_TRY = judge_tries.Try("ten_month_average", (("months", LOOK_BACK_MONTHS),))


@dataclass(frozen=True)
class Judged:
    """The answer: the luck figure beside its mark, simply holding the shares over the same months,
    and the years a rule of this figure needs to reach the mark (infinite when not above cash)."""

    figure: float
    holding: float
    mark: float
    months: int
    years: float
    passes: bool
    tried: judge_tries.Try = TEN_MONTH_TRY

    @property
    def line(self) -> str:
        """The row the command prints."""
        return (
            f"ten-month average, {self.months} month ends: luck figure {self.figure:.2f} "
            f"(mark {self.mark}), {'passes' if self.passes else 'does not pass'}; holding the "
            f"shares {self.holding:.2f}; years needed to reach the mark {self.years:.0f}"
        )


def _read(
    closes: NDArray[np.int64],
    weights: NDArray[np.int64],
    cash: NDArray[np.float64],
    mark: float,
    shown: bool = False,
) -> tuple[float, bool]:
    """The book's figure above cash, and whether it passes: two trades, at the mark, and not the
    board's too good to be true (its yearly Sharpe, here of months). Simply holding buys once and is
    `shown`, never judged, so it needs no second trade."""
    book = judge_book.run(closes, weights, BOOK_PENCE, judge_book.Costs())
    held = [0, *(row[0] for row in book.held)]
    trades = sum(a != b for a, b in zip(held[1:], held[:-1], strict=True))
    trades = max(trades, judge_luck.FEWEST_TRADES) if shown else trades
    excess = replace(book, returns=book.returns - cash)
    got = judge_luck.read(excess, 0.0, trades, mark)
    if isinstance(got, judge_luck.Nothing):
        raise ValueError(f"nothing to judge: {got.why}")
    sharpe = float(excess.returns.mean() / excess.returns.std()) * 12**0.5
    return got.figure, got.figure >= mark and sharpe <= judge_rung_luck.TOO_GOOD


def judged(door: Callable[[Line], Sequence[Bar]]) -> Judged:
    """The rule on the century the door holds; refused when shares and cash differ in months."""
    shares, cash = door(FRENCH_SHARES), door(FRENCH_CASH)
    if [b.day for b in shares] != [b.day for b in cash]:
        raise ValueError("the shares and the cash do not hold the same month ends")
    pence = np.array([round(b.close * 100) for b in shares], dtype=np.int64)
    rate = np.array([float(b.close) for b in cash])
    rose = (rate[1:] / rate[:-1] - 1)[LOOK_BACK_MONTHS - 1 :]  #: the judged months' own cash gain
    up = [
        pence[i] * LOOK_BACK_MONTHS > pence[i + 1 - LOOK_BACK_MONTHS : i + 1].sum()
        for i in range(LOOK_BACK_MONTHS - 1, len(pence) - 1)
    ]  #: decided at a month end, held from the next
    closes = pence[LOOK_BACK_MONTHS:, None]
    weights = np.where(np.array(up), judge_book.FULL, 0).astype(np.int64)[:, None]
    mark = max(dict(judge_rung_luck.LUCK.marks)["mark"], judge_tries.mark(1))
    figure, passes = _read(closes, weights, rose, mark)
    holding, _ = _read(closes, np.full_like(weights, judge_book.FULL), rose, mark, shown=True)
    months = len(closes)
    years = months / 12 * (mark / figure) ** 2 if figure > 0 else float("inf")
    return Judged(figure, holding, mark, months, years, passes)


if __name__ == "__main__":  #: the command: `python -m lab.judge_long`
    sys.stdout.write(judged(history_bars.reader(Path(os.environ["KESTREL2_DATA"]))).line + "\n")
