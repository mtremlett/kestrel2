"""judge_final - the new ladder's one answer for one strategy, joined from all its rungs.

PASSED when every rung passes; the PAPER TRIAL when only luck refuses, its figure from 2 to its
mark (DECISIONS, 12 Dec, "five checks and a paper trial"); else REFUSED, each refusing rung named.
The size is the survival rung's. A rung that gave no answer is a fault said by name, never a pass.
No mark moves here."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from enum import Enum
from typing import NamedTuple

from lab import (
    judge_book,
    judge_costs,
    judge_luck,
    judge_rung_costs,
    judge_rung_luck,
    judge_rung_survival,
)
from lab.judge_planted import PLANTED_CAPITAL, PlantedMarket
from lab.judge_rung import Rung
from lab.worlds import World

TRIAL_FLOOR = 2.0  #: the luck figure from which a book earns a paper trial
LUCK, SURVIVAL = "luck", "survival"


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
