"""judge_rung_luck - THE LUCK RUNG: the yesterday-sign book of one line passed only with its mean
day 3.16 widened errors above nothing, the mark rising with every rule tried; column frozen."""

from __future__ import annotations

from collections.abc import Iterable

import numpy as np

from lab import judge_book, judge_luck, judge_tries
from lab.judge_rung import Answer, Column, Rung, Said
from lab.worlds import Plant, World

LUCKY = {"luck-none": Plant(None, years=10), "luck-edge": Plant(1.0, years=10)}
#: no edge, and a yearly Sharpe of 1.0, ten years each: the second is 3.16 standard errors out
TOO_GOOD = 2.0  #: a yearly Sharpe over this, read from the book, is stopped as a likely bug


def too_good(book: judge_book.Book) -> bool:
    """A yearly Sharpe over `TOO_GOOD`, from the same daily book: stopped, never passed."""
    r = book.returns
    spread = float(r.std())
    return spread > 0 and float(r.mean()) / spread * judge_luck.DAYS_A_YEAR**0.5 > TOO_GOOD


def stands(
    book: judge_book.Book,
    trades: int,
    marks: dict[str, float],
    tries: Iterable[judge_tries.Try] = (),
) -> bool:
    """Passes only with its mean day above cash at the mark (rising with every rule tried);
    a figure too good to be true is stopped; nothing to judge counts as no."""
    mark = max(marks["mark"], judge_tries.mark(max(1, judge_tries.count(tries))))
    got = judge_luck.read(book, 0.0, trades, mark)
    return isinstance(got, judge_luck.Read) and got.figure >= mark and not too_good(book)


def sign_book(world: World) -> tuple[judge_book.Book, int]:
    """Yesterday's sign held in the last line (line 0 drew a tail): its book, its trades."""
    r = world.returns[-1]
    sign = np.sign(r[:-1])
    return judge_book.Book((), sign * r[1:]), 1 + int((np.diff(sign) != 0).sum())


def chance(world: World, marks: dict[str, float]) -> bool:
    """The luck rung's answer for a market: its sign book stands at the mark."""
    book, trades = sign_book(world)
    return stands(book, trades, marks)


LUCK = Rung("luck", (("mark", 3.16),), chance, LUCKY)  #: 3.16: the root of ten years
LUCK_COLUMN: Column = (  #: no edge refused in 99 of 100; an edge passes in 80 of 200 or more
    LUCK.marks,
    {"luck-none": Answer(False, 0.99, 200), "luck-edge": Answer(True, 0.4, 200)},
)


def says() -> Said:
    """After the costs; the market with no edge is the one it alone must refuse."""
    return Said(2, LUCK, LUCK_COLUMN, {"luck-none": "luck"})
