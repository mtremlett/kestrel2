"""judge_rung_recent - the recent-window rung of the new ladder (his 21 Dec "recent-window test ...
holding and the 200-day rule as the yardstick", RB-407): over the last five whole calendar years at
least 3 were above cash and the strategy still stands within 2 errors of the years before them; and
at equal risk it is behind neither holding nor the 200-day rule. It can only refuse or shrink a
strategy, never choose one. A weak rung the row names. Placed last; its column is frozen in
`placed()`."""

from __future__ import annotations

from datetime import date
from math import isfinite
from typing import NamedTuple

import numpy as np
from numpy.typing import NDArray

from lab import judge_book, judge_market, judge_years
from lab.judge_holdings import Holdings
from lab.judge_rung import Answer, Placed, Rung
from lab.judge_rung_luck import sign_book
from lab.worlds import Plant, World, dates

RECENTLY = {"recent-edge": Plant(1.0), "recent-dead": Plant(None, fault="dead")}
RECENTLY |= {"recent-none": Plant(None), "recent-four": Plant(1.0, years=4)}
#: a true 1.0, an edge of 2.0 turned to a loss of -0.7 five years ago, none, and four years only
RECENT_MARKS = (("up", 3.0), ("same", -2.0), ("plain", 0.0))
#: whole years above cash of the last five, at least; errors from the years before, over; errors
#: past each plain yardstick at equal risk, at least
SHAKEN = -1.0  #: errors under the years before from which a strategy is halved, short of refused


class Read(NamedTuple):
    """The whole years above cash of the last five, how far those five stand from the years before,
    and past the nearest plain yardstick: the last two in errors, None where unread."""

    up: int
    changed: float | None
    plain: float | None


def read(
    book: judge_book.Book, days: tuple[date, ...], plain: judge_market.Plain | None
) -> Read | None:
    """The book's last five whole calendar years; None while it has fewer."""
    got = judge_years.read(book, days)
    if got.last_five is None:
        return None
    last = [y.span.errors for y in got.years if y.whole][-judge_years.LAST_YEARS :]
    beside = None if plain is None else judge_market.beside_plain(book.returns, plain)
    return Read(sum(e is not None and e > 0 for e in last), judge_years.changed(got), beside)


def passes(got: Read | None, marks: dict[str, float]) -> bool:
    """Yes only with every part read and at its mark; a figure that is no number is a no."""
    return (
        got is not None
        and got.changed is not None
        and got.plain is not None
        and got.up >= marks["up"]
        and got.changed > marks["same"]
        and got.plain >= marks["plain"]
    )


def own(h: Holdings) -> Read | None:
    """A strategy's own daily book, the cash fund's gain off it, beside the first fund (the
    market) and every fund held equally, each with the cash fund's gain off too."""
    moves = h.closes[1:] / h.closes[:-1] - 1
    over: NDArray[np.float64] = np.vstack([np.zeros((1, moves.shape[1])), moves - moves[:, -1:]])
    known = np.concatenate((h.closes[:1, 0], h.closes[:-1, 0])).astype(np.float64)
    plain = judge_market.Plain(over[:, 0], over.mean(axis=1), known)
    return read(h.own_book()[0], h.days, plain)


def holdings(h: Holdings, marks: dict[str, float]) -> bool:
    """This rung asked of a strategy's own holdings."""
    return passes(own(h), marks)


def share(h: Holdings) -> float:
    """The part of its size the last five years leave a strategy: half when they stand `SHAKEN` or
    further under the years before, the whole otherwise, nothing when that cannot be read."""
    got = own(h)
    if got is None or got.changed is None or not isfinite(got.changed):
        return 0.0
    return 0.5 if got.changed <= SHAKEN else 1.0


def lately(world: World, marks: dict[str, float]) -> bool:
    """The rung's answer for a planted market: its sign book on the market's own days, beside the
    lines held equally, which are the market there."""
    market = world.returns[:, 1:].mean(axis=0)
    known = np.exp(np.concatenate(([0.0], np.cumsum(market)[:-1])))
    plain = judge_market.Plain(market, market, known)
    return passes(read(sign_book(world)[0], dates(world.returns.shape[1])[1:], plain), marks)


RECENT_RUNG = Rung("recent", RECENT_MARKS, lately, RECENTLY)


def placed() -> Placed:
    """This rung in its place and its answers, fixed before it was first run: a true 1.0 passes 3
    in 4, no edge is refused 6 in 10, an edge gone or under five years refused."""
    answers = {
        "recent-edge": Answer(True, 0.75, 200),
        "recent-none": Answer(False, 0.6, 200),
        "recent-dead": Answer(False, 0.9, 50),
        "recent-four": Answer(False, 1.0, 20),
    }
    weak = " [weak: refuses or shrinks, never a proof]"
    owns = {world: "recent" for world, answer in answers.items() if not answer.passes}
    return Placed(11, RECENT_RUNG, answers, owns, weak)
