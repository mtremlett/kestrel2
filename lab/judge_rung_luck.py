"""judge_rung_luck - the luck rung of the new ladder: the yesterday-sign book of one line passed
only with its mean day 3.16 widened errors above nothing. Its column is frozen in `placed()`."""

from __future__ import annotations

from collections.abc import Iterable

import numpy as np

from lab import judge_book, judge_luck, judge_tries
from lab.judge_holdings import Holdings
from lab.judge_rung import Answer, Placed, Rung
from lab.worlds import Plant, World

LUCKY = {"luck-none": Plant(None, years=10), "luck-edge": Plant(1.0, years=10)}
#: no edge, and a yearly Sharpe of 1.0, ten years each: the second is 3.16 standard errors out


TOO_GOOD = 2.0  #: a yearly Sharpe over this, read from the book, is stopped as a likely bug


SURE = 2.0  #: errors over it at which the held days alone are stopped: a true edge by chance is not
IDLE_PART = 0.01  #: of its swing: a day that moves less is idle, in a book not told its days held


def too_good(book: judge_book.Book) -> bool:
    """A yearly Sharpe over `TOO_GOOD`, from the same daily book: stopped, never passed."""
    r = book.returns
    spread = float(r.std())
    return spread > 0 and float(r.mean()) / spread * judge_luck.DAYS_A_YEAR**0.5 > TOO_GOOD


def paper_only(book: judge_book.Book) -> bool:
    """Too good on the days it is held, those exposed to a line but cash, for days in cash hide it
    (RB-1057): over `TOO_GOOD` there by `SURE` errors, as a rule seldom held has few days to read. A
    true edge held a few days a year reads the same as a bug does, so it bars real money alone."""
    r, year = book.returns, judge_luck.DAYS_A_YEAR**0.5
    spread = float(r.std())
    held = r[np.abs(r) > IDLE_PART * spread if book.exposed is None else book.exposed]
    over = held - TOO_GOOD * float(held.std()) / year
    return len(held) >= 3 and float(np.ptp(held)) > 1e-12 and judge_luck.stand(over) > SURE


def stands(
    book: judge_book.Book,
    trades: int,
    marks: dict[str, float],
    tries: Iterable[judge_tries.Try] = (),
) -> bool:
    """A book passes only with its mean day above cash (none paid) at the mark widened errors, the
    mark rising with every rule ever tried (`tries`, none given: one) and never under the rung's
    own; one too good to be true, or so on its days held, is stopped. One with nothing to judge
    (under two trades, or days that never move) is told apart by the read itself and, a rung's
    answer being yes or no, counts here as no."""
    mark = max(marks["mark"], judge_tries.mark(max(1, judge_tries.count(tries))))
    got = judge_luck.read(book, 0.0, trades, mark)
    stopped = too_good(book) or paper_only(book)
    return isinstance(got, judge_luck.Read) and got.figure >= mark and not stopped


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


def holdings(h: Holdings, marks: dict[str, float]) -> bool:
    """This rung asked of a strategy's own holdings: its own book's luck at its trades."""
    book, trades = h.own_book()
    return stands(book, trades, marks)
