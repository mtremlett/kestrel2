"""What the ladder tells beside its answer and never judges by (moved out of `judge_final`: only
tests ask it)."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from datetime import date, timedelta
from decimal import Decimal
from typing import NamedTuple

import numpy as np

from desk.command import CAPITAL
from desk.lines import Line
from desk.orders import Leg, charges
from desk.store import Bar
from lab import cell, judge_book, judge_crash, judge_walk, rung_cpcv, rung_liquidity
from lab import rung as first_rung
from lab.cell import Cell, Key, Trade
from lab.judge_final import Final, _held, _walked, answer
from lab.judge_planted import PlantedMarket
from lab.rung import Answer, Priced

PLANTED_RULE = "breakout_20_10"  #: the label of the planted trips' cell in the old rungs' keys:
#: a rule with no author's figure on file, so the first rung prices its trips unasked
PLANTED_DAY = date(2000, 1, 3)  #: the planted market's first session for the old rungs' dated reads
ONE = Decimal(1)  #: the price of a volume bar: the liquidity rung reads its volume alone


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
