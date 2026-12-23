"""judge_final - the new ladder's one answer for one strategy, joined from all its rungs.

PASSED, for real money, when every rung passes. The PAPER TRIAL (O723, his 23 Dec) when it still
gains with every cost doubled, whatever else refuses it, but never one too good to be true, a
fault in what it read. Else REFUSED. Every answer names each rung asked that refused.
The size is the survival rung's. A rung that gave no answer is a fault said by name, never a pass.
Beside it, told and never judged by: the worst purged fold, the capacity in pounds and each unseen
line's answer, each the old rung's own reading of the strategy's trips. No mark moves here."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Mapping
from dataclasses import replace
from datetime import date, datetime, timedelta
from decimal import Decimal
from enum import Enum
from pathlib import Path
from typing import NamedTuple

import numpy as np
from numpy.typing import NDArray

from desk.command import CAPITAL
from desk.lines import Line
from desk.orders import Leg, charges
from desk.store import Bar
from lab import (
    cell,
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
    rung_cpcv,
    rung_liquidity,
)
from lab import rung as first_rung
from lab.cell import Cell, Key, Trade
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
from lab.rung import Answer, Priced
from lab.worlds import SWING, YEAR, World

VERDICTS = Path("judge", "verdicts.jsonl")  #: the saved answers, under KESTREL2_DATA (`record`)
TRIAL_FLOOR = 2.0  #: the luck figure under which a planted book cannot pass: the rest is not asked
LUCK, SURVIVAL, MARKET, WALK, CRASH = "luck", "survival", "market", "walk", "crash"
PAID = "costs"  #: the costs rung, the one the paper door asks
SAME = 1e-9  #: two daily Sharpes this close are one: rounding is no edge
STRATEGY_RUNGS = ("costs", MARKET, WALK, CRASH)  #: the rungs asked of a strategy's own book
CRASH_DAYS, CRASH_FALL = 30, 0.05  #: a 5% fall over a held spell in the market's middle year
SHORT_YEARS = 8  #: a short planted market, the length the door's frozen rates are read on
SHORT_SEEDS = range(40)  #: the fixed seeds the short rates were measured on
SHORT_RATES = {  #: of SHORT_SEEDS: (most reaching PASSED, most reaching the trial or better)
    "flat": (1, 17),  #: on paper 11 on 23 Dec, two spreads up (O725)
    "rides": (1, 40),
    "edge": (2, 40),  #: a true 1.0 edge: at least two PASSED (a floor)
}  #: measured 18 Dec; read here, never copied
HOLDS = (HELD - 6, HELD, HELD + 6)  #: the settings the walk chooses among: sessions held a trip
PLANTED_RULE = "breakout_20_10"  #: the label of the planted trips' cell in the old rungs' keys:
#: a rule with no author's figure on file, so the first rung prices its trips unasked
PLANTED_DAY = date(2000, 1, 3)  #: the planted market's first session for the old rungs' dated reads
ONE = Decimal(1)  #: the price of a volume bar: the liquidity rung reads its volume alone


class Silent(ValueError):
    """A rung that stands gave no answer: said by name, never counted a pass."""


class Verdict(Enum):
    """The three answers, and the board's word for any of them from a ladder not proven."""

    PASSED = "passed"
    PAPER_TRIAL = "paper trial"
    REFUSED = "refused"
    UNPROVEN = "unproven"  #: the ladder's pass rates not counted since a rung last changed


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
    return Final(Verdict.PAPER_TRIAL if _gains(said) else Verdict.REFUSED, refused, size)


def costs_said(
    passed: bool,
    closes: judge_walk.Grid,
    held: judge_walk.Grid,
    returns: NDArray[np.float64],
    cash_line: bool = False,
    capital: int = PLANTED_CAPITAL,  #: the book's own: whole shares differ on any other sum
) -> Said:
    """The costs rung's answer, and beside it the two figures the paper door reads: the book's
    Sharpe (its figure) and that of holding the lines it ever holds, in equal parts every day (its
    mark), from the first day it holds one, a last line that is cash paid off both."""
    lines = (held > 0).any(axis=0)
    if cash_line:
        lines[-1] = False
    if not lines.any():
        return Said(passed)
    first = int((held[:, lines] > 0).any(axis=1).argmax())
    weights = np.zeros_like(held)
    weights[first:, lines] = judge_book.TAKEN // int(lines.sum())
    book = judge_book.run(closes, weights, capital, judge_book.Costs())
    kept = book.returns.copy()
    if cash_line:  #: as `own_book` pays it: the cash fund's gain off the part a book uses
        within = (np.array(book.held) * closes).sum(axis=1) / np.array(book.equity)
        used = np.maximum(weights.sum(axis=1) / judge_book.FULL, within)
        kept[first + 1 :] -= used[first:-1] * (closes[first + 1 :, -1] / closes[first:-1, -1] - 1)
    own, hold = (float(r.mean() / (r.std() or 1.0)) for r in (returns[first:], kept[first:]))
    return Said(passed, own, hold)


def _gains(said: Mapping[str, Said]) -> bool:
    """THE PAPER DOOR: costs passed it and it beat holding the same lines (a higher Sharpe, his
    yes of 23 Dec 2026, O734), survival names a size to trade it at, and neither luck nor
    the walk refused it for a fault: a book unread (no figure) or too good (at its mark or over)."""
    if LUCK not in said or PAID not in said or not said[PAID].passed:
        return False
    own, hold = said[PAID].figure, said[PAID].mark
    if own is None or hold is None or own <= hold + SAME:  #: a rider ties, to the last bit
        return False
    asked_ = [said[n] for n in (LUCK, WALK) if n in said and not said[n].passed]
    faults = [s for s in asked_ if s.figure is None or s.figure >= (s.mark or 0.0)]
    return not faults and SURVIVAL in said and bool(said[SURVIVAL].size)


def _rows(path: Path) -> list[dict[str, object]]:
    """The saved answers, oldest first; none without the file."""
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as lines:
        return [json.loads(text) for text in lines]


def record(
    data: Path,
    strategy: str,
    got: Final,
    said: Mapping[str, Said],
    at: datetime,
    code_sha: str | None = None,
    ladder: str | None = None,
) -> bool:
    """THE ONE WRITER of a strategy's final answer: one line of `VERDICTS` under `data`
    (`strategy`, `verdict`, `judged`, each rung's pass or fail, luck's figure and mark, the size,
    the code's hash, and the code mark of the `ladder` that gave it, when told). Written only when
    the newest line says another answer, other rungs or another luck figure or mark, so a re-run
    under newer code adds nothing; True when written."""
    path = data / VERDICTS
    rungs = {name: "pass" if one.passed else "fail" for name, one in sorted(said.items())}
    luck = said.get(LUCK)
    figure = [luck.figure, luck.mark] if luck is not None else None
    row: dict[str, object] = {
        "strategy": strategy,
        "verdict": got.verdict.value,
        "rungs": rungs,
        "luck": figure,
    }
    mine = [old for old in _rows(path) if old["strategy"] == strategy]
    if mine and {key: mine[-1].get(key) for key in row} == row:
        return False
    row |= {"judged": at.isoformat(), "size": got.size, "code_sha": code_sha}
    row |= {} if ladder is None else {"ladder": ladder}
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as out:
        out.write(json.dumps(row) + "\n")
    return True


def passed_strategies(path: Path) -> tuple[str, ...]:
    """THE ONE READER: the strategies whose newest saved answer is PASSED, in the order first
    judged; never a paper trial or a refusal."""
    newest = {str(row["strategy"]): Verdict(row["verdict"]) for row in _rows(path)}
    return tuple(name for name, said in newest.items() if said is Verdict.PASSED)


def trial_sizes(path: Path) -> dict[str, float]:
    """The strategies whose newest saved answer is a PAPER TRIAL, each with the size its survival
    rung named; one saved with no size is left out, never given one."""
    newest = {str(row["strategy"]): row for row in _rows(path)}
    return {
        name: float(str(row["size"]))
        for name, row in newest.items()
        if Verdict(row["verdict"]) is Verdict.PAPER_TRIAL and row.get("size") is not None
    }


def costs_of(strategy: PlantedMarket) -> Said:
    """The costs rung asked of the strategy's own holdings: its gain stays above the rung's floor
    with every cost of the desk's one schedule doubled (never of the rung's own probe)."""
    read = judge_costs.read(strategy.closes, strategy.weights, PLANTED_CAPITAL, judge_book.Costs())
    passed = judge_rung_costs.stands(read, dict(judge_rung_costs.COSTS.marks))
    return costs_said(passed, strategy.closes, strategy.weights, strategy.book.returns)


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
    return Said(judge_rung_market.apart(got, dict(judge_rung_market.MARKET_MARKS)))


def _held(closes: judge_walk.Grid, setting: int) -> judge_walk.Grid:
    """The planted strategy's rule at a setting: held the first `setting` sessions of each trip."""
    on = np.arange(len(closes)) % PERIOD < setting
    return np.where(on, judge_book.TAKEN, 0).astype(np.int64)[:, None]


def walk_of(strategy: PlantedMarket) -> Said:
    """The walk-forward rung asked of the strategy's own closes and costs: each year after the
    fifth held at the setting chosen on the years before, the years joined at the luck mark
    raised by every setting tried; its figure (none if unread) and that mark said beside."""
    got = _walked(strategy)
    settings = HOLDS if _plants(strategy) else (0,)
    tries = [judge_tries.Try("setting", (("n", s),)) for s in settings]
    mark = max(dict(judge_rung_walk.WALK_MARKS)["mark"], judge_tries.mark(judge_tries.count(tries)))
    read = judge_luck.read(got.joined, 0.0, len(got.steps), mark)
    figure = read.figure if isinstance(read, judge_luck.Read) else None
    chosen = len(settings) > 1  #: one setting: nothing was chosen, so the walk refuses nothing
    return Said(figure is not None and (figure >= mark or not chosen), figure, mark)


def _plants(strategy: PlantedMarket) -> bool:
    """Whether the strategy holds exactly the planted rule, which brings settings."""
    return bool(np.array_equal(strategy.weights, _held(strategy.closes, HELD)))


def _own(strategy: PlantedMarket) -> judge_walk.Strategy:
    """A strategy that is not the planted rule: what it holds each day, whatever the setting."""
    return lambda closes, _setting: strategy.weights[: len(closes)]


def _walked(strategy: PlantedMarket) -> judge_walk.Walk:
    """The walk over the strategy's own closes: each year after the fifth held as the strategy
    holds it, the planted rule alone at the setting chosen on the years before."""
    years = len(strategy.closes) // YEAR
    windows = tuple(
        judge_walk.Window(f"y{y}", y * YEAR, (y + 1) * YEAR)
        for y in range(judge_rung_walk.OWN_YEARS, years)
    )
    rule, settings = (_held, HOLDS) if _plants(strategy) else (_own(strategy), (0,))
    return judge_walk.walk(strategy.closes, rule, settings, windows, BOOK_PENCE, judge_book.Costs())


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


def answer(
    strategy: PlantedMarket, crashes: list[judge_crash.Crash], seed: int, tries: int = 1
) -> Final:
    """The whole ladder's one answer for a strategy's own book: luck and survival beside every rung
    of `STRATEGY_RUNGS`, the crash read at the size survival names (none named: none traded). A book
    luck cannot read, or stops as too good, is refused there alone, as is one luck or the market
    refuses and costs too. The luck mark rises with `tries`, rules searched."""
    book, trades = strategy.book, _trades(strategy)
    marks = dict(judge_rung_luck.LUCK.marks)
    marks["mark"] = max(marks["mark"], judge_tries.mark(tries))
    got = judge_luck.read(book, 0.0, trades, marks["mark"])
    stopped = judge_rung_luck.too_good(book)
    figure = got.figure if isinstance(got, judge_luck.Read) and not stopped else None
    luck = Said(judge_rung_luck.stands(book, trades, marks), figure, marks["mark"])
    if figure is None:  #: too good, or unread: neither door opens
        return Final(Verdict.REFUSED, (LUCK,), None)
    asks = {LUCK: luck, PAID: costs_of(strategy)}
    if not asks[PAID].passed:  #: no paper; with luck far off or the market refusing, no pass either
        asks[MARKET] = market_of(strategy)
        if figure < TRIAL_FLOOR or not asks[MARKET].passed:
            return Final(Verdict.REFUSED, tuple(n for n, s in asks.items() if not s.passed), None)
    kept = judge_rung_survival.read(book, seed, trades * judge_survival.YEAR / len(book.returns))
    survival = Said(kept.passes, kept.figure, kept.mark, kept.size)
    said = asked(strategy, crashes, kept.size or 0.0)
    return final((LUCK, SURVIVAL, *STRATEGY_RUNGS), {**said, LUCK: luck, SURVIVAL: survival})


def _entries(strategy: PlantedMarket) -> int:
    """The times the strategy went from holding nothing to holding: its own trades, as made."""
    on = strategy.weights[:, 0] != 0
    return int(on[0]) + int(np.count_nonzero(on[1:] & ~on[:-1]))


def _trades(strategy: PlantedMarket) -> int:
    """The trades luck is told of: the strategy's own entries as made; the planted rule alone is
    told three to each entry, the count the frozen rates were read on."""
    entries = _entries(strategy)
    return entries * 3 if _plants(strategy) else entries


def asked(
    strategy: PlantedMarket, crashes: list[judge_crash.Crash], size: float
) -> dict[str, Said]:
    """Every rung of `STRATEGY_RUNGS` asked of one planted strategy's own book."""
    return {
        CRASH: crash_of(strategy, crashes, size),
        PAID: costs_of(strategy),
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


class Shown(NamedTuple):
    """What the told figures read beyond the strategy's own book: the line its trips are priced
    as, that line's daily volume in shares, and the closes of each line it was never tuned on."""

    line: Line
    volume: int
    unseen: Mapping[str, judge_walk.Grid]


class Told(NamedTuple):
    """Beside the answer, information and never a gate: the mean gain out of sample of the worst
    purged, embargoed fold (the cpcv rung's worst split), the most pounds of pot the strategy can
    trade (the liquidity rung's capacity), and the first rung's answer and t on each line it was
    never tuned on at the setting fitted on its own (the transfer study's). A figure not made is
    said by name in `faults`, never left out."""

    worst_fold: Decimal | None
    capacity: Decimal | None
    unseen: tuple[tuple[str, Answer, Decimal | None], ...]
    faults: tuple[str, ...]

    @property
    def words(self) -> str:
        """The three figures in his words, each fault named."""
        fold = "unread" if self.worst_fold is None else f"{self.worst_fold:+.4%} a trade"
        pounds = "unread" if self.capacity is None else f"about {self.capacity:,.0f} pounds"
        lines = ", ".join(
            f"{n} {a.name} (t {'unread' if t is None else f'{t:.2f}'})" for n, a, t in self.unseen
        )
        return (
            f"worst purged fold {fold}; capacity {pounds}; on lines it was never tuned on: "
            f"{lines or 'no line it was never tuned on'}" + "".join(f"; {f}" for f in self.faults)
        )


def tape(closes: judge_walk.Grid, weights: judge_walk.Grid, line: Line) -> first_rung.Verdict:
    """The strategy's round trips on `closes`, each bought at the close its holding starts and
    sold at the close it ends, sized at the book's stake of the desk's capital, every leg priced
    by the desk's one cost model and judged by the first rung's own rule; session n is dated
    `PLANTED_DAY` plus n days, so the old rungs' folds and volumes read it."""
    on = np.concatenate(([False], weights[:, 0] > 0, [False]))
    starts, ends = np.flatnonzero(~on[:-1] & on[1:]), np.flatnonzero(on[:-1] & ~on[1:])
    stake = CAPITAL * judge_book.TAKEN / judge_book.FULL
    trips = []
    for b, s in zip(starts.tolist(), ends.tolist(), strict=True):
        marked = s >= len(closes)  #: still held at the end: sold at its last close, marked
        s = min(s, len(closes) - 1)
        buy, sell = Decimal(int(closes[b, 0])) / 100, Decimal(int(closes[s, 0])) / 100
        n, held = int(stake / buy), (_day(b), _day(s))
        paid = charges(line, Leg.BUY, n, buy, Decimal(1)) + charges(
            line, Leg.SALE, n, sell, Decimal(1)
        )
        trips.append(Priced(Trade(*held), n, n * buy, n * sell, paid, held, None, marked))
    data = hashlib.sha256(closes.tobytes() + weights.tobytes()).hexdigest()
    key = Key(Cell(PLANTED_RULE, line, PLANTED_DAY, _day(len(closes) - 1)), cell.LOADED, data)
    return first_rung.verdict(key, tuple(trips))


def _day(n: int) -> date:
    return PLANTED_DAY + timedelta(n)


def told(strategy: PlantedMarket, shown: Shown) -> Told:
    """The worst purged fold, the capacity and each unseen line, each the built rung's own."""
    own = tape(strategy.closes, strategy.weights, shown.line)
    faults: list[str] = []
    crossed = rung_cpcv.judge(own)
    worst = min((s.outside for s in crossed.splits), default=None)
    if worst is None:
        faults.append(f"folds: {crossed.reason}")
    days = [_day(n) for n in range(len(strategy.closes))]
    depth = rung_liquidity.judge(own, [Bar(d, ONE, ONE, ONE, ONE, shown.volume) for d in days])
    if depth.capacity is None:
        faults.append(f"capacity: the liquidity rung answered {depth.answer.name}, no volume read")
    return Told(worst, depth.capacity, *_transfer(strategy, shown, faults))


def _transfer(
    strategy: PlantedMarket, shown: Shown, faults: list[str]
) -> tuple[tuple[tuple[str, Answer, Decimal | None], ...], tuple[str, ...]]:
    """The first rung's answer on each unseen line held at the setting the walk chose on the
    strategy's own line for its last year (the middle of the best stretch, never a lone peak)."""
    if not shown.unseen:
        return (), tuple(faults)
    at = _walked(strategy).steps[-1].setting
    said = {n: tape(c, _held(c, at), shown.line) for n, c in shown.unseen.items()}
    return tuple((n, v.answer, v.t) for n, v in said.items()), tuple(faults)


def answered(
    strategy: PlantedMarket, crashes: list[judge_crash.Crash], seed: int, shown: Shown
) -> tuple[Final, Told]:
    """The ladder's one answer, unchanged, and beside it what is told and never judged by."""
    return answer(strategy, crashes, seed), told(strategy, shown)
