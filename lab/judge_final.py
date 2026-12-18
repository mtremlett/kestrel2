"""judge_final - the new ladder's one answer for one strategy, joined from all its rungs.

PASSED when every rung passes; the PAPER TRIAL when only luck, the walk or survival refuse, each
its figure from 2 to its own unchanged mark (DECISIONS, 12 Dec, "five checks and a paper trial";
his 18 Dec, "do not be too strict"); else REFUSED, each refusing rung named.
The size is the survival rung's. A rung that gave no answer is a fault said by name, never a pass.
No mark moves here."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import replace
from enum import Enum
from typing import NamedTuple

import numpy as np

from desk.lines import Line
from desk.store import Bar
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
    judge_survival,
    judge_tries,
    judge_walk,
)
from lab.history_bars import Daily
from lab.judge_planted import (
    FIRST_CLOSE,
    HELD,
    PERIOD,
    PLANTED_CAPITAL,
    PLANTED_YEARS,
    PlantedMarket,
    planted_market,
)
from lab.judge_rung import BOOK_PENCE, Rung
from lab.worlds import SWING, YEAR, World

TRIAL_FLOOR = 2.0  #: the luck, walk or survival figure from which a book earns a paper trial
LUCK, SURVIVAL, MARKET, WALK, CRASH = "luck", "survival", "market", "walk", "crash"
STRATEGY_RUNGS = ("costs", MARKET, WALK, CRASH)  #: the rungs asked of a strategy's own book
NEAR_RUNGS = (LUCK, WALK, SURVIVAL)  #: the rungs whose figure under its mark may still earn a trial
CRASH_DAYS, CRASH_FALL = 30, 0.05  #: a 5% fall over a held spell in the market's middle year
SHORT_YEARS = 8  #: a short planted market, the length the door's frozen rates are read on
SHORT_SEEDS = range(40)  #: the fixed seeds the short rates were measured on
SHORT_RATES = {  #: of SHORT_SEEDS: (most reaching PASSED, most reaching the trial or better)
    "none": (1, 2),
    "rides": (1, 2),
    "edge": (2, 40),  #: a true 1.0 edge: at least two PASSED (a floor)
}  #: measured 18 Dec; read here, never copied
HOLDS = (HELD - 6, HELD, HELD + 6)  #: the settings the walk chooses among: sessions held a trip


class Silent(ValueError):
    """A rung that stands gave no answer: said by name, never counted a pass."""


class VaultSeen(ValueError):
    """A rule's second look at a line's sealed last year, refused by name."""


class Vault:
    """The final judge's one door to the last twelve months: a rule reads a line there once."""

    def __init__(self, door: Daily) -> None:
        """Hold the daily door whose vault is read, and what has been read so far."""
        self.door, self.seen = door, set[tuple[str, Line]]()

    def read(self, rule: str, line: Line) -> list[Bar]:
        """The line's vault bars for the rule, once; a second read raises `VaultSeen`."""
        if (rule, line) in self.seen:
            raise VaultSeen(f"{rule} has read the vault of {line.symbol} once already")
        got = list(self.door.vault(line))
        self.seen.add((rule, line))
        return got


class Verdict(Enum):
    """The three answers."""

    PASSED = "passed"
    PAPER_TRIAL = "paper trial"
    REFUSED = "refused"


class Said(NamedTuple):
    """One rung's answer: yes or no, and what the join needs of luck, the walk and survival (each
    its figure and mark) and of survival (its size)."""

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
    if all(n in NEAR_RUNGS and _near(said[n]) for n in refused):
        return Final(Verdict.PAPER_TRIAL, refused, size)
    return Final(Verdict.REFUSED, refused, size)


def _near(s: Said) -> bool:
    """A refusal by a figure from `TRIAL_FLOOR` to its own mark (one at or over it is too good)."""
    return s.figure is not None and s.mark is not None and TRIAL_FLOOR <= s.figure < s.mark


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
    fifth held at the setting chosen on the years before, the years joined at the luck mark
    raised by every setting tried; its figure (none if unread) and that mark said beside."""
    years = len(strategy.closes) // YEAR
    windows = tuple(
        judge_walk.Window(f"y{y}", y * YEAR, (y + 1) * YEAR)
        for y in range(judge_rung_walk.OWN_YEARS, years)
    )
    got = judge_walk.walk(strategy.closes, _held, HOLDS, windows, BOOK_PENCE, judge_book.Costs())
    tries = [judge_tries.Try("setting", (("n", s),)) for s in HOLDS]
    mark = max(dict(judge_rung_walk.WALK_MARKS)["mark"], judge_tries.mark(judge_tries.count(tries)))
    read = judge_luck.read(got.joined, 0.0, len(got.steps), mark)
    figure = read.figure if isinstance(read, judge_luck.Read) else None
    return Said(figure is not None and figure >= mark, figure, mark)


def crash_of(strategy: PlantedMarket, crashes: list[judge_crash.Crash], size: float) -> Said:
    """The crash rung asked of the strategy's own book at the survival rung's size: the book's
    gain and loss scaled to `size`, each named crash read against the capital given. A crash not
    traded through is untested, never survived."""
    cap = PLANTED_CAPITAL
    scaled = [cap + round(size * (e - cap)) for e in strategy.book.equity]
    book = replace(strategy.book, equity=tuple(scaled))
    got = judge_rung_crash.read(book, cap, crashes)
    return Said(got is judge_rung_crash.Verdict.SURVIVED)


def riding(seed: int, years: int = PLANTED_YEARS) -> PlantedMarket:
    """A strategy that only rides the market: its one line rises at a yearly Sharpe of 1.0 and the
    strategy holds it every day, so its book is the market's own and no edge of its own."""
    moves = SWING * np.random.default_rng(seed).standard_normal(years * YEAR) + SWING / YEAR**0.5
    closes = np.rint(FIRST_CLOSE * np.exp(np.cumsum(moves))).astype(np.int64)[:, None]
    weights = np.full((years * YEAR, 1), judge_book.TAKEN, dtype=np.int64)
    book = judge_book.run(closes, weights, PLANTED_CAPITAL, judge_book.Costs())
    return PlantedMarket(closes, weights, book)


def answer(strategy: PlantedMarket, crashes: list[judge_crash.Crash], seed: int) -> Final:
    """The whole ladder's one answer for a strategy's own book: luck and survival beside every rung
    of `STRATEGY_RUNGS`, the crash read at the size survival names (none named: none traded). A book
    whose luck figure is under `TRIAL_FLOOR` (or stopped), or that the market rung refuses, is
    refused there alone: no later rung could lift it to a trial."""
    book, trades = strategy.book, len(strategy.book.returns) // PERIOD * 3
    marks = dict(judge_rung_luck.LUCK.marks)
    got = judge_luck.read(book, 0.0, trades, marks["mark"])
    stopped = judge_rung_luck.too_good(book)
    figure = got.figure if isinstance(got, judge_luck.Read) and not stopped else None
    luck = Said(judge_rung_luck.stands(book, trades, marks), figure, marks["mark"])
    if figure is None or figure < TRIAL_FLOOR:  #: no trial or pass is possible: the rest add names
        return Final(Verdict.REFUSED, (LUCK,), None)
    riding_it = market_of(strategy)
    if not riding_it.passed:  #: the cheapest rung that refuses a ride: nothing later gives a trial
        return Final(Verdict.REFUSED, (MARKET,) if luck.passed else (LUCK, MARKET), None)
    per_year = trades * judge_survival.YEAR / len(book.returns)
    kept = judge_rung_survival.read(book, seed, per_year)
    survival = Said(kept.passes, kept.figure, kept.mark, kept.size)
    said = asked(strategy, crashes, kept.size or 0.0)
    return final((LUCK, SURVIVAL, *STRATEGY_RUNGS), {**said, LUCK: luck, SURVIVAL: survival})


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


def crashed(
    seed: int, sharpe: float, years: int = PLANTED_YEARS
) -> tuple[PlantedMarket, list[judge_crash.Crash]]:
    """The one planted market of `seed` with a named crash inside its trading years: its line
    falls `CRASH_FALL` over `CRASH_DAYS` sessions of a held spell, the book paid on those prices."""
    m = planted_market(seed, sharpe, years)
    first = (years // 2) * YEAR + 2
    cut = np.ones(len(m.closes))
    cut[first : first + CRASH_DAYS] = 1 - CRASH_FALL * np.linspace(0, 1, CRASH_DAYS)
    cut[first + CRASH_DAYS :] = 1 - CRASH_FALL
    closes = np.rint(m.closes * cut[:, None]).astype(np.int64)
    book = judge_book.run(closes, m.weights, PLANTED_CAPITAL, judge_book.Costs())
    named = [judge_crash.Crash("planted", first, first + CRASH_DAYS)]
    return PlantedMarket(closes, m.weights, book), named


def answer_on_one_market(seed: int, sharpe: float, years: int = PLANTED_YEARS) -> Final:
    """The whole ladder's answer for one seeded strategy on its one market, crash named."""
    strategy, named = crashed(seed, sharpe, years)
    return answer(strategy, named, seed)
