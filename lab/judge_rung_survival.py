"""judge_rung_survival - the survival rung of the new ladder (PLUMB 9b): it names the largest size
at which the account keeps its worst fall inside 15% (his ruling, 4 Dec) in 95 of 100 histories of
ten years drawn again with the gain halved, and passes only when at that size the halved gain is
still at least 1% of the account a year. The size goes with the answer; paper may trade no larger.
It names a size only, the limit is not loosened. Placed fourth, its column frozen in `placed()`."""

from __future__ import annotations

from collections.abc import Mapping
from typing import NamedTuple

import numpy as np

from lab import judge_book, judge_luck, judge_rung, judge_survival, judge_together
from lab.judge_holdings import Holdings
from lab.judge_rung import Answer, Placed, Rung
from lab.judge_rung_luck import sign_book
from lab.worlds import Plant, World

FALL_LIMIT = 0.15  #: the worst fall of the account the desk keeps; it never moves
KEPT_SHARE = 0.95  #: the share of drawn histories that must stay inside it
YEARS_LIVED = 10  #: the years each history lives
LARGEST_SIZE = (
    1.0  #: the largest size, the whole account (the order gate's own cap is the caller's)
)
MIN_GAIN = 0.01  #: the halved gain, a year, of the account at the size named
SURVIVAL = {"survival-edge": Plant(1.0), "survival-none": Plant(None)}
#: a true yearly Sharpe of 1.0 gets a size; no edge earns nothing, so never passes
NOISE = (2 * KEPT_SHARE * (1 - KEPT_SHARE) / judge_survival.HISTORIES) ** 0.5
#: the standard error of the difference between the kept shares of two independent draws
TOGETHER_SHARE = KEPT_SHARE + 2 * NOISE
#: the share the joint cut is found at, so that a fresh draw still keeps `KEPT_SHARE`


class Named(NamedTuple):
    """The size named (None: no size keeps the account inside the limit) and the halved gain a year
    of the account at that size, costs inside the book's days."""

    size: float | None
    gain: float


def named(book: judge_book.Book, seed: int, limit: float = FALL_LIMIT) -> Named:
    """The largest size inside the limit in the kept share of histories, and the halved gain a year
    at that size (the size scales the returns, so costs are read at the size passed)."""
    size = judge_survival.size(book, limit, KEPT_SHARE, YEARS_LIVED, seed, LARGEST_SIZE)
    halved = float(judge_survival.calm(book.returns).mean())
    return Named(size, 0.0 if size is None else halved * size * judge_survival.YEAR)


class Held(NamedTuple):
    """Each held strategy's size by its name after the one cut, the part of its own survival size
    it kept, and why the set was refused ("" when it was not; then no strategy has a size)."""

    sizes: dict[str, float]
    part: float
    refused: str = ""


def held(books: Mapping[str, judge_book.Book], seed: int) -> Held:
    """Before another strategy is sent on: each held one at its own survival size, the book of all
    of them at those sizes drawn again together and every size cut by the same part until it keeps
    inside the limit in `TOGETHER_SHARE` of them, above the desk's share by the draws' own noise;
    no size rises. Days that do not line up, or a strategy no size keeps inside,
    are refused by name, and then nothing is given a size."""
    if not books:
        raise ValueError("no strategy is held, so there is nothing to size together")
    if len({book.returns.size for book in books.values()}) > 1:
        counts = ", ".join(f"{name} {book.returns.size}" for name, book in books.items())
        return Held({}, 0.0, f"days do not line up, each strategy's days: {counts}")
    alone = {name: named(book, seed).size for name, book in books.items()}
    unsized = [name for name, size in alone.items() if size is None]
    if unsized:
        return Held({}, 0.0, f"no size keeps it inside the limit: {', '.join(unsized)}")
    sizes = [size for size in alone.values() if size is not None]
    cut = judge_together.together(
        list(books.values()), sizes, FALL_LIMIT, TOGETHER_SHARE, YEARS_LIVED, seed
    )
    if cut is None:
        return Held({}, 0.0, f"no cut keeps them inside the limit together: {', '.join(books)}")
    return Held(dict(zip(books, cut.sizes, strict=True)), cut.part)


def floor_cost(size: float, trades: float, account: int) -> float:
    """What the commission's floor adds a year at `size`, as a share of the account: each of the
    `trades` a year pays the floor where its smaller trade would otherwise pay less, so costs read
    at the full size would not hold at the size named."""
    costs = judge_book.Costs()
    extra = costs.of(round(size * account)) - size * costs.of(account)
    return max(0.0, extra) * trades / account


class Read(NamedTuple):
    """The rung's answer with the size named, and its figure beside its own mark, on the luck
    rung's footing: the book's own gain a year at that size, net of the floor of its costs, over
    its widened error at that size; the mark is the gain that, halved, still keeps `MIN_GAIN`, so
    the figure reaches the mark exactly when the rung passes. No size, or no gain above nothing,
    reads no figure: never a paper trial."""

    passes: bool
    size: float | None
    figure: float | None = None
    mark: float | None = None


def read(
    book: judge_book.Book,
    seed: int,
    trades: float = 0,
    account: int = judge_rung.BOOK_PENCE,
    limit: float = FALL_LIMIT,
) -> Read:
    """A size is named and, at that size and with the floor of its costs paid, the halved gain
    earns at least `MIN_GAIN` a year of the account of `account` pence; figure and mark beside."""
    got = named(book, seed, limit)
    if got.size is None:
        return Read(False, None)
    floor = floor_cost(got.size, trades, account)
    passed = got.gain - floor >= MIN_GAIN
    days, mean = book.returns, float(book.returns.mean())
    if mean <= 0 or np.ptp(days) <= 0:
        return Read(passed, got.size)
    error = got.size * mean / judge_luck.stand(days) * judge_survival.YEAR
    whole = got.size * mean * judge_survival.YEAR - floor
    return Read(passed, got.size, whole / error, (2 * MIN_GAIN + floor) / error)


def passes(
    book: judge_book.Book,
    seed: int,
    trades: float = 0,
    account: int = judge_rung.BOOK_PENCE,
    limit: float = FALL_LIMIT,
) -> bool:
    """The rung's pass or refusal of `read`."""
    return read(book, seed, trades, account, limit).passes


def per_year(trades: int, book: judge_book.Book) -> float:
    """A book's trades as trades a year over its days."""
    return trades * judge_survival.YEAR / book.returns.size


def survives(world: World, seed: int, limit: float = FALL_LIMIT) -> bool:
    """The rung's answer for a market: its sign book passes, its trades paying the floor."""
    book, trades = sign_book(world)
    return passes(book, seed, per_year(trades, book), limit=limit)


SURVIVAL_SEED = 0  #: the draws the board's survival answer is made from, for every market


def surviving(world: World, marks: dict[str, float]) -> bool:
    """The rung's answer for a market as the board asks it: at its own limit, on the one seed."""
    return survives(world, SURVIVAL_SEED, marks["limit"])


SURVIVAL_RUNG = Rung("survival", (("limit", FALL_LIMIT),), surviving, SURVIVAL)


def placed() -> Placed:
    """This rung in its place, its answers fixed beforehand: a true yearly Sharpe of 1.0 gets a
    size and passes in at least 80 of 100 markets; no edge never does."""
    answers = {"survival-edge": Answer(True, 0.8, 100), "survival-none": Answer(False, 0.9, 100)}
    owns = {"rare": "survival", "survival-none": "survival"}  #: no edge: survival alone refuses it
    return Placed(4, SURVIVAL_RUNG, answers, owns)


def holdings(h: Holdings, marks: dict[str, float]) -> bool:
    """This rung asked of a strategy's own holdings: its drawn histories."""
    book, trades = h.own_book()
    return passes(book, SURVIVAL_SEED, per_year(trades, book), limit=marks["limit"])
