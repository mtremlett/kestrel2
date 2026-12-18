"""judge_rung_luck - the luck rung of the new ladder: the yesterday-sign book of one line passed
only with its mean day 3.16 widened errors above nothing. Its column is frozen in `placed()`."""

from __future__ import annotations

from collections.abc import Iterable

import numpy as np

from lab import judge_book, judge_luck, judge_tries
from lab.judge_rung import Answer, Placed, Rung
from lab.worlds import Plant, World

LUCKY = {"luck-none": Plant(None, years=10), "luck-edge": Plant(1.0, years=10)}
#: no edge, and a yearly Sharpe of 1.0, ten years each: the second is 3.16 standard errors out


LUCK_MARK, LUCK_YEARS = 3.16, 25  #: the mark for a book read over this many years of its own


def years_mark(years: int, base: float = LUCK_MARK) -> float:
    """The luck mark for a book read over `years` years: the 25-year mark, narrowed by the root of
    the years' share of 25 (20 years: 2.83), the one yearly bar every rung of years is held to."""
    return base * (years / LUCK_YEARS) ** 0.5


def tried_mark(years: int, tries: int, base: float = LUCK_MARK) -> float:
    """`years_mark`, raised only when `tries` rules tried lift the 5% figure over the base mark."""
    raised = judge_tries.mark(tries)
    own = years_mark(years, base)
    return max(own, raised) if raised > judge_tries.FLOOR_MARK else own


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
    """A book passes only with its mean day above cash (none paid) at the mark widened errors, the
    mark rising with every rule ever tried (`tries`, none given: one) and never under the rung's
    own; a figure too good to be true is stopped. One with nothing to judge (under two trades, or
    days that never move) is told apart by the read itself and, a rung's answer being yes or no,
    counts here as no."""
    mark = max(marks["mark"], judge_tries.mark(max(1, judge_tries.count(tries))))
    got = judge_luck.read(book, 0.0, trades, mark)
    return isinstance(got, judge_luck.Read) and got.figure >= mark and not too_good(book)


def sign_book(world: World) -> tuple[judge_book.Book, int]:
    """The yesterday-sign rule held in the market's last line (line 0 drew a tail, 12 of 200 past
    2 where 4 is chance, seen before this choice; the bands also hold on seeds 1000-1199): its book
    the move times yesterday's sign, and its trades, each turn of the sign opening one."""
    r = world.returns[-1]
    sign = np.sign(r[:-1])
    return judge_book.Book((), sign * r[1:]), 1 + int((np.diff(sign) != 0).sum())


def chance(world: World, marks: dict[str, float]) -> bool:
    """The luck rung's answer for a market: its sign book stands at the mark."""
    book, trades = sign_book(world)
    return stands(book, trades, marks)


LUCK = Rung("luck", (("mark", 3.16),), chance, LUCKY)  #: 3.16: the root of ten years


def placed() -> Placed:
    """This rung, its place, its frozen answers and the market it owns."""
    return Placed(  #: no edge refused in 99 of 100; an edge passes in 80 of 200 or more
        2,
        LUCK,
        {"luck-none": Answer(False, 0.99, 200), "luck-edge": Answer(True, 0.4, 200)},
        {"luck-none": "luck", "copies": "luck"},
    )
