"""judge_final - the new ladder's one answer for one strategy, joined from all its rungs.

PASSED, for real money, when every rung passes. The PAPER TRIAL (O723, his 23 Dec) when it still
gains with every cost doubled, whatever else refuses it, but never one too good to be true, a
fault in what it read. Else REFUSED. Every answer names each rung asked that refused.
The size is the survival rung's. A rung that gave no answer is a fault said by name, never a pass.
Beside it `record` keeps what is told and never judged by: the worst fold and the capacity in
pounds (`judge_told`). No mark moves here."""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Iterable, Mapping
from dataclasses import replace
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import NamedTuple

import numpy as np
from numpy.typing import NDArray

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
from lab.judge_kept import Store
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

VERDICTS = Path("judge", "verdicts.jsonl")  #: the saved answers, under KESTREL2_DATA (`record`)
TRIAL_FLOOR = 2.0  #: the luck figure under which a planted book cannot pass: the rest is not asked
LUCK, SURVIVAL, MARKET, WALK, CRASH = "luck", "survival", "market", "walk", "crash"
LABELS = (
    "luck",
    "chance",
    "years",
)  #: told, and vote no more (his 23 Dec, O742); survival only sizes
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
}  #: measured 18 Dec, never copied
HOLDS = (HELD - 6, HELD, HELD + 6)  #: the walk's settings: sessions held a trip
PLANTED_KINDS = {"flat": (0.0, False), "rides": (0.0, True), "edge": (1.0, False)}  #: sharpe, rides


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
    note: str = ""  #: a label on the answer, never a vote: an untested crash
    paper_only: bool = False  #: luck's: too good on the days it is held, so never real money yet


class Final(NamedTuple):
    """One strategy's answer, the rungs that refused it, and the size it may trade."""

    verdict: Verdict
    refused: tuple[str, ...]
    size: float | None


def final(standing: Iterable[str], said: Mapping[str, Said], searched: int = 1) -> Final:
    """Join the answers of every rung that stands; one with no answer raises `Silent`. A find
    picked from `searched` settings (over one) is refused, luck named, under that count's mark."""
    names = tuple(standing)
    silent = [n for n in names if n not in said]
    if silent:
        raise Silent(f"no answer from rung(s) {silent}: a rung that stands must answer")
    size = said[SURVIVAL].size if SURVIVAL in said else None
    size = size if size is not None and math.isfinite(size) and size > 0 else None
    luck = said.get(LUCK)  #: unread (no figure) or too good (refused at its mark or over): a veto
    unread = luck is not None and (
        luck.figure is None
        or not math.isfinite(luck.figure)  #: no number is no reading
        or _faulted(luck)  #: nor a mark that is none
        or (searched > 1 and luck.figure < judge_tries.mark(searched))  #: its tries explain it
    )
    refused = tuple(
        n
        for n in names
        if (n == LUCK and (unread or said[n].paper_only))
        or (n == SURVIVAL and size is None)  #: it sizes only: no size, nothing to trade
        or not (said[n].passed or n in LABELS or n == SURVIVAL)
    )
    if not refused:
        return Final(Verdict.PASSED, (), size)
    door = _gains(said) and not (luck is not None and unread and searched > 1)
    return Final(Verdict.PAPER_TRIAL if door else Verdict.REFUSED, refused, size)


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


def _faulted(said: Said) -> bool:
    """Whether a rung refused a figure at its mark or over: too good. One too good on its days held
    alone is barred from real money by name (`paper_only`), and no fault here."""
    at_mark = said.figure is not None and not said.figure < (said.mark or 0.0)
    return at_mark and not said.passed and not said.paper_only


def luck_said(passed: bool, book: judge_book.Book, trades: int, mark: float) -> Said:
    """THE ONE ANSWER of the luck rung as the join takes it: no figure for a book unread or too good
    to be true, which no door opens to; one too good on its days held alone is for paper only."""
    got = judge_luck.read(book, 0.0, trades, mark)
    read = isinstance(got, judge_luck.Read) and not judge_rung_luck.too_good(book)
    figure = got.figure if read and isinstance(got, judge_luck.Read) else None
    return Said(passed, figure, mark, paper_only=judge_rung_luck.paper_only(book))


def _gains(said: Mapping[str, Said]) -> bool:
    """THE PAPER DOOR: costs passed it and it beat holding the same lines (a higher Sharpe, his
    yes of 23 Dec 2026, O734), survival names a size to trade it at, and neither luck nor
    the walk refused it for a fault: a book unread (no figure) or too good (at its mark or over)."""
    if LUCK not in said or PAID not in said or not said[PAID].passed:
        return False
    own, hold = said[PAID].figure, said[PAID].mark
    if own is None or hold is None or not own - hold > SAME:  #: a tie, or no number, is shut
        return False
    asked_ = [said[n] for n in (LUCK, WALK) if n in said and not said[n].passed]
    faults = [s for s in asked_ if s.figure is None or _faulted(s)]
    size = said[SURVIVAL].size if SURVIVAL in said else None
    return not faults and size is not None and math.isfinite(size) and size > 0


def _door(said: Mapping[str, Said]) -> dict[str, object]:
    """The paper door's two figures and why it shut, in words."""
    one = said[PAID]
    gap = None if one.figure is None or one.mark is None else one.mark - one.figure
    why = "costs refused it" if not one.passed else "no figures against holding"
    if one.passed and gap is not None:
        why = "it beat holding" if gap < -SAME else f"it did not beat holding: short by {gap:.2f}"
    return {"sharpe": one.figure, "holding": one.mark, "why": why}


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
    told: Mapping[str, object] | None = None,
) -> bool:
    """THE ONE WRITER of a strategy's final answer: one line of `VERDICTS` under `data`
    (`strategy`, `verdict`, `judged`, each rung's pass or fail, luck's figure and mark, the size,
    the code's hash, and the code mark of the `ladder` that gave it and the figures `told` beside
    it, when given). Written only when the newest line says another answer, other rungs, another
    luck figure or mark or other figures told, so a re-run under newer code adds nothing; True when
    written."""
    path = data / VERDICTS
    rungs = {name: "pass" if one.passed else "fail" for name, one in sorted(said.items())}
    luck = said.get(LUCK)
    figure = [luck.figure, luck.mark] if luck is not None else None
    row: dict[str, object] = {
        "strategy": strategy,
        "verdict": got.verdict.value,
        "rungs": rungs,
        "luck": figure,
        "size": got.size,  #: a changed size is a changed answer: no order sized on an old one
    }
    if PAID in said:
        row["door"] = _door(said)
    if told is not None:
        row["told"] = json.loads(json.dumps(dict(told)))  #: as the file gives it back
    mine = [old for old in _rows(path) if old["strategy"] == strategy]
    if mine and {key: mine[-1].get(key) for key in row} == row:
        return False
    row |= {"judged": at.isoformat(), "code_sha": code_sha}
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


def judged_size(path: Path, strategy: str) -> float:
    """The part of the account the strategy's newest saved answer was judged at, the most any order
    of it may use (his 23 Dec, O738); 0 where none was named, so nothing is ever bought for it."""
    newest = [row for row in _rows(path) if row["strategy"] == strategy]
    size = newest[-1].get("size") if newest else None
    return 0.0 if size is None else float(str(size))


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
    """The costs rung asked of the strategy's own holdings, every cost doubled."""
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
            out[rung.name] = luck_said(passed, book, trades, marks["mark"])
        elif rung.name == SURVIVAL:
            book, _ = judge_rung_luck.sign_book(world)
            out[rung.name] = Said(passed, size=judge_rung_survival.named(book, seed).size)
        else:
            out[rung.name] = Said(passed)
    return out


def market_of(strategy: PlantedMarket) -> Said:
    """The market rung asked of the strategy's own daily book beside its one line."""
    c = strategy.closes[:, 0].astype(np.float64)
    r = np.concatenate(([0.0], c[1:] / c[:-1] - 1.0))
    got = judge_market.read(strategy.book, r, [judge_market.Line(r, 0, len(r) - 1)])
    return Said(judge_rung_market.apart(got, {"left": judge_rung_market.BATCH_MARK}))


def _held(closes: judge_walk.Grid, setting: int) -> judge_walk.Grid:
    """The planted strategy's rule at a setting: held the first `setting` sessions of each trip."""
    on = np.arange(len(closes)) % PERIOD < setting
    return np.where(on, judge_book.TAKEN, 0).astype(np.int64)[:, None]


def walk_of(strategy: PlantedMarket) -> Said:
    """The walk-forward rung asked of the strategy's closes: its figure and the raised luck mark."""
    got = _walked(strategy)
    settings = HOLDS if _plants(strategy) else (0,)
    tries = [judge_tries.Try("setting", (("n", s),)) for s in settings]
    mark = max(dict(judge_rung_walk.WALK_MARKS)["mark"], judge_tries.mark(judge_tries.count(tries)))
    read = judge_luck.read(got.joined, 0.0, len(got.steps), mark)
    figure = read.figure if isinstance(read, judge_luck.Read) else None
    return Said(judge_rung_walk.votes(figure, mark, chosen=len(settings) > 1), figure, mark)


def _plants(strategy: PlantedMarket) -> bool:
    """Whether the strategy holds exactly the planted rule, which brings settings."""
    return bool(np.array_equal(strategy.weights, _held(strategy.closes, HELD)))


def _own(strategy: PlantedMarket) -> judge_walk.Strategy:
    """A strategy that is not the planted rule: what it holds each day, whatever the setting."""
    return lambda closes, _setting: strategy.weights[: len(closes)]


def _walked(strategy: PlantedMarket) -> judge_walk.Walk:
    """The walk over the strategy's own closes, the planted rule alone at the setting chosen."""
    years = len(strategy.closes) // YEAR
    windows = tuple(
        judge_walk.Window(f"y{y}", y * YEAR, (y + 1) * YEAR)
        for y in range(judge_rung_walk.OWN_YEARS, years)
    )
    rule, settings = (_held, HOLDS) if _plants(strategy) else (_own(strategy), (0,))
    return judge_walk.walk(strategy.closes, rule, settings, windows, BOOK_PENCE, judge_book.Costs())


def crash_of(strategy: PlantedMarket, crashes: list[judge_crash.Crash], size: float) -> Said:
    """The crash rung asked of the book at survival's `size`; an untraded crash is untested."""
    cap = PLANTED_CAPITAL
    scaled = [cap + round(size * (e - cap)) for e in strategy.book.equity]
    book = replace(strategy.book, equity=tuple(scaled))
    got = judge_rung_crash.read(book, cap, crashes)
    note = "untested" if got is judge_rung_crash.Verdict.UNTESTED else ""
    return Said(got is judge_rung_crash.Verdict.SURVIVED, note=note)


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
    """The whole ladder's answer for a strategy's own book: luck, survival and every rung of
    `STRATEGY_RUNGS`; a book luck cannot read is refused there alone, as is one picked as the best
    of `tries` settings whose luck figure does not beat what that many tries give by chance."""
    book, trades = strategy.book, _trades(strategy)
    marks = dict(judge_rung_luck.LUCK.marks)
    marks["mark"] = max(marks["mark"], judge_tries.mark(tries))
    luck = luck_said(judge_rung_luck.stands(book, trades, marks), book, trades, marks["mark"])
    figure = luck.figure
    chance = tries > 1 and figure is not None and figure < judge_tries.mark(tries)
    if figure is None or chance:  #: too good, unread, or a find its tries explain: no door opens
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


def _sources() -> list[Path]:
    """Every module of `lab` and `desk`: the code an answer can reach, whatever it imports."""
    here = Path(__file__).parent
    return sorted([*here.glob("*.py"), *(here.parent / "desk").glob("*.py")])


def _code_hash() -> str:
    """A digest of every source's name and bytes, and of numpy's version: a count's code."""
    digest = hashlib.sha256(np.__version__.encode())
    for f in _sources():
        digest.update(f.name.encode() + f.read_bytes())  # bounded: one source file
    return digest.hexdigest()


def short_counts(store: Store, kind: str) -> tuple[int, int]:
    """(passed, reaching the trial or better) of the `SHORT_SEEDS` markets of one `PLANTED_KINDS`
    kind: answered once for the code and markets that made it, read back after."""
    sharpe, ride = PLANTED_KINDS[kind]
    parts = {
        "kind": kind,
        "code": _code_hash(),
        "years": str(SHORT_YEARS),
        "seeds": str(SHORT_SEEDS),
    }

    def make() -> bytes:
        got = []
        for seed in SHORT_SEEDS:
            strategy, named = crashed(seed, sharpe, SHORT_YEARS)
            strategy = riding(seed, SHORT_YEARS) if ride else strategy
            got.append(answer(strategy, named, seed).verdict)
        better = (Verdict.PASSED, Verdict.PAPER_TRIAL)
        return json.dumps([got.count(Verdict.PASSED), sum(v in better for v in got)]).encode()

    passed, trial = json.loads(store.keep(parts, make).data)
    return passed, trial
