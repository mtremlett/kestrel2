"""judge_pot - A NAMED SET OF BOOKS JUDGED AS ONE POT: its luck, its gain over the market, its falls

The books are the ones given, by name, never chosen here. They are weighed from the early days alone
(`judge_together.one_book`) and the pot is judged on the later days only, three answers: the luck
figure against the ladder's mark, the yearly gain over the market scaled to the pot's own swing,
and the share of a year's days drawn again in runs in which the pot falls no more than 20 per cent,
against 95 in 100. It passes only when all three stand. No rung, mark or ticket reads it. Beside it
the command tells how many different bets the books hold (`real_bets`), which moves no answer."""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from lab import judge_book, judge_luck, judge_rung_luck, judge_survival, judge_together
from lab.real_bets import real_bets

POT_FALL = 0.20  #: the worst fall the pot may have
POT_INSIDE = 0.95  #: of the years drawn again, the share that must stay inside it
POT_DRAW = 1


@dataclass(frozen=True)
class Verdict:
    """The pot's three answers and whether all three stand."""

    luck: float
    over_market: float
    inside: float
    passed: bool


def judge(
    books: list[judge_book.Book], market: NDArray[np.float64], insample: int, seed: int = POT_DRAW
) -> Verdict:
    """The pot of `books` (weights from the first `insample` days) judged on the later days."""
    if len(market) != books[0].returns.size or not 0 < insample < len(market) - 2:
        raise ValueError(f"market {len(market)} days, insample {insample}: no later days to judge")
    pot = judge_together.one_book(books, insample).returns[insample:]
    later = market[insample:]
    mark = dict(judge_rung_luck.LUCK.marks)["mark"]
    read = judge_luck.read(judge_book.Book((), pot), 0.0, judge_luck.FEWEST_TRADES, mark)
    if not isinstance(read, judge_luck.Read):
        raise ValueError(f"the pot cannot be read: {read.why}")
    if float(later.std()) == 0.0:
        raise ValueError("the market does not move after the early days")
    gain = pot.mean() - later.mean() * pot.std() / later.std()
    drawn = judge_survival.calm(pot)[judge_survival.days_drawn(pot.size, 1, seed)]
    path = np.cumprod(1 + drawn, axis=1)
    peak = np.maximum(np.maximum.accumulate(path, axis=1), 1.0)
    inside = float(np.mean(np.max(1 - path / peak, axis=1) <= POT_FALL))
    over = float(gain) * judge_survival.YEAR
    return Verdict(
        read.figure, over, inside, read.figure >= mark and over > 0 and inside >= POT_INSIDE
    )


def main(file: Path) -> int:
    """Judge the books of a JSON file (insample, market, books by name) and say it; 0 if passed."""
    said = json.loads(file.read_text(encoding="utf-8"))  # bounded: one named file of books
    books = [judge_book.Book((), np.array(days)) for _, days in sorted(said["books"].items())]
    today, crash = real_bets({name: np.array(days) for name, days in said["books"].items()})
    got = judge(books, np.array(said["market"]), int(said["insample"]))
    sys.stdout.write(
        f"luck {got.luck:.2f}, yearly gain over the market {got.over_market:.4f}, "
        f"years inside {POT_FALL:.0%} fall {got.inside:.1%} (need {POT_INSIDE:.0%}): "
        f"{'PASS' if got.passed else 'FAIL'}\n"
        f"real bets {today:.2f} of {len(books)}, {crash:.2f} in a crash\n"
    )
    return 0 if got.passed else 1


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
