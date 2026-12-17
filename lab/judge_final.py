"""judge_final - the new ladder's one answer for one strategy, joined from all its rungs.

PASSED when every rung passes; the PAPER TRIAL when only luck refuses, its figure from 2 to its
mark (DECISIONS, 12 Dec, "five checks and a paper trial"); else REFUSED, each refusing rung named.
The size is the survival rung's. A rung that gave no answer is a fault said by name, never a pass.
No mark moves here."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import replace
from enum import Enum
from typing import NamedTuple

import numpy as np

from lab import (
    judge_book,
    judge_costs,
    judge_crash,
    judge_luck,
    judge_market,
    judge_rung_costs,
    judge_rung_crash,
    judge_rung_luck,
    judge_rung_market,
    judge_rung_survival,
    judge_rung_walk,
    judge_tries,
    judge_walk,
)
from lab.judge_planted import HELD, PERIOD, PLANTED_CAPITAL, PlantedMarket
from lab.judge_rung import BOOK_PENCE, Rung
from lab.worlds import YEAR, World

TRIAL_FLOOR = 2.0  #: the luck figure from which a book earns a paper trial
LUCK, SURVIVAL, MARKET, WALK, CRASH = "luck", "survival", "market", "walk", "crash"
STRATEGY_RUNGS = ("costs", MARKET, WALK, CRASH)  #: the rungs asked of a strategy's own book
HOLDS = (HELD - 6, HELD, HELD + 6)  #: the settings the walk chooses among: sessions held a trip


class Silent(ValueError):
    """A rung that stands gave no answer: said by name, never counted a pass."""


class Verdict(Enum):
    """The three answers."""

    PASSED = "passed"
    PAPER_TRIAL = "paper trial"
    REFUSED = "refused"


class Said(NamedTuple):
    """One rung's answer: yes or no, and what the join needs of luck (its figure and mark) and of
    survival (its size)."""

    passed: bool
    figure: float | None = None
    mark: float | None = None
    size: float | None = None


class Final(NamedTuple):
    """One strategy's answer, the rungs that refused it, and the size it may trade."""

    verdict: Verdict
    refused: tuple[str, ...]
    size: float | None


def final(standing: Iterable[str], said: Mapping[str, Said]) -> Final:
    """Join the answers of every rung that stands; one with no answer raises `Silent`."""
    names = tuple(standing)
    silent = [n for n in names if n not in said]
    if silent:
        raise Silent(f"no answer from rung(s) {silent}: a rung that stands must answer")
    refused = tuple(n for n in names if not said[n].passed)
    size = said[SURVIVAL].size if SURVIVAL in said else None
    if not refused:
        return Final(Verdict.PASSED, (), size)
    luck = said.get(LUCK)
    if (
        refused == (LUCK,)
        and luck is not None
        and luck.figure is not None
        and luck.mark is not None
        and TRIAL_FLOOR <= luck.figure < luck.mark
    ):
        return Final(Verdict.PAPER_TRIAL, refused, size)
    return Final(Verdict.REFUSED, refused, size)


def costs_of(strategy: PlantedMarket) -> Said:
    """The costs rung asked of the strategy's own holdings: its gain stays above the rung's floor
    with every cost of the desk's one schedule doubled (never of the rung's own probe)."""
    read = judge_costs.read(strategy.closes, strategy.weights, PLANTED_CAPITAL, judge_book.Costs())
    return Said(judge_rung_costs.stands(read, dict(judge_rung_costs.COSTS.marks)))


def through(world: World, rungs: Iterable[Rung], seed: int) -> dict[str, Said]:
    """Every rung asked of one planted market, luck's figure and survival's size read beside."""
    out: dict[str, Said] = {}
    for rung in rungs:
        marks = dict(rung.marks)
        passed = rung.judge(world, marks)
        if rung.name == LUCK:
            book, trades = judge_rung_luck.sign_book(world)
            got = judge_luck.read(book, 0.0, trades, marks["mark"])
            stopped = judge_rung_luck.too_good(book)  #: too good to be true: never a trial
            figure = got.figure if isinstance(got, judge_luck.Read) and not stopped else None
            out[rung.name] = Said(passed, figure, marks["mark"])
        elif rung.name == SURVIVAL:
            book, _ = judge_rung_luck.sign_book(world)
            out[rung.name] = Said(passed, size=judge_rung_survival.named(book, seed).size)
        else:
            out[rung.name] = Said(passed)
    return out


def market_of(strategy: PlantedMarket) -> Said:
    """The market rung asked of the strategy's own daily book beside its one line: what is left
    after the market's share stands the rung's errors above nothing. A one-line strategy's lines
    held equally are the market itself, so that second figure is no yardstick here."""
    c = strategy.closes[:, 0].astype(np.float64)
    r = np.concatenate(([0.0], c[1:] / c[:-1] - 1.0))
    got = judge_market.read(strategy.book, r, [judge_market.Line(r, 0, len(r) - 1)])
    left = dict(judge_rung_market.MARKET_MARKS)["left"]
    return Said(isinstance(got, judge_market.Read) and got.after_market_errors >= left)


def _held(closes: judge_walk.Grid, setting: int) -> judge_walk.Grid:
    """The planted strategy's rule at a setting: held the first `setting` sessions of each trip."""
    on = np.arange(len(closes)) % PERIOD < setting
    return np.where(on, judge_book.TAKEN, 0).astype(np.int64)[:, None]


def walk_of(strategy: PlantedMarket) -> Said:
    """The walk-forward rung asked of the strategy's own closes and costs: each year after the
    tenth held at the setting chosen on the years before, the years joined at the luck mark
    raised by every setting tried."""
    years = len(strategy.closes) // YEAR
    windows = tuple(
        judge_walk.Window(f"y{y}", y * YEAR, (y + 1) * YEAR)
        for y in range(judge_rung_walk.OWN_YEARS, years)
    )
    got = judge_walk.walk(strategy.closes, _held, HOLDS, windows, BOOK_PENCE, judge_book.Costs())
    tries = [judge_tries.Try("setting", (("n", s),)) for s in HOLDS]
    mark = max(dict(judge_rung_walk.WALK_MARKS)["mark"], judge_tries.mark(judge_tries.count(tries)))
    read = judge_luck.read(got.joined, 0.0, len(got.steps), mark)
    return Said(isinstance(read, judge_luck.Read) and read.figure >= mark)


def crash_of(strategy: PlantedMarket, crashes: list[judge_crash.Crash], size: float) -> Said:
    """The crash rung asked of the strategy's own book at the survival rung's size: the book's
    gain and loss scaled to `size`, each named crash read against the capital given. A crash not
    traded through is untested, never survived."""
    cap = PLANTED_CAPITAL
    scaled = [cap + round(size * (e - cap)) for e in strategy.book.equity]
    book = replace(strategy.book, equity=tuple(scaled))
    got = judge_rung_crash.read(book, cap, crashes)
    return Said(got is judge_rung_crash.Verdict.SURVIVED)


def asked(
    strategy: PlantedMarket, crashes: list[judge_crash.Crash], size: float
) -> dict[str, Said]:
    """Every rung of `STRATEGY_RUNGS` asked of one planted strategy's own book."""
    return {
        CRASH: crash_of(strategy, crashes, size),
        "costs": costs_of(strategy),
        MARKET: market_of(strategy),
        WALK: walk_of(strategy),
    }
