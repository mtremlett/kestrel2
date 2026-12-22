"""judge_rung_market - the market rung of the new ladder: what is left of the daily book after the
market's share, and again after its own lines held equally, must each stand 2 widened errors above
nothing, both read on the days the lines are judged. Its column is frozen in `placed()`.

The market is the grid's first fund, traded or not. Paper asks a strategy's book beside the funds it
traded itself: a leveraged or inverse one as its plain index, and a strategy of one fund not beside
that fund held, which is itself, but past its own share of the fund. Real money asks that and, as
it always has, the book beside every fund of the grid held equally. One mark for both."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType

import numpy as np
from numpy.typing import NDArray

from lab import judge_book, judge_market
from lab.judge_holdings import Holdings
from lab.judge_rung import Answer, Placed, Rung
from lab.judge_rung_luck import sign_book
from lab.judge_rung_survival import MIN_GAIN
from lab.worlds import SIDE_SWING, SWING, YEAR, Plant, StrategyMarket, World, strategy_market

MARKET_MARKS = (
    ("left", 2.0),
)  #: widened errors above nothing, after the market and after the lines
JOIN = 500  #: sessions a line is held back from the judged days, its rise or fall inside them
#: the strategies it is asked: (link to the market, true edge, what line 3 does before it joins,
#: the market's own yearly Sharpe); a rising market is where a ride earns on its own book
MARKET_KINDS = {
    "rides": (1.0, None, None, 0.0),
    "holds": (None, None, None, 0.0),
    "double": (2.0, None, None, 0.0),
    "subset": (None, None, None, 0.0),
    "rides-up": (1.0, None, None, 1.0),
    "holds-up": (None, None, None, 1.0),
    "double-up": (2.0, None, None, 1.0),
    "subset-up": (None, None, None, 1.0),
    "edge": (0.3, 1.0, None, 0.0),
    "edge-after-a-rise": (0.3, 1.0, 0.5, 0.0),
    "edge-after-a-fall": (0.3, 1.0, -0.4, 0.0),
}


def planted(seed: int, kind: str) -> tuple[StrategyMarket, int]:
    """A strategy of a planted kind, and the first judged day of line 3. `strategy_market` plants a
    true edge as a yesterday-sign echo in the strategy's own noise, which only a trader of that sign
    earns: so the strategy here trades it (one day's sign, the next day's move), beside its share
    of the market. A rise or fall of line 3 lies on the judged days before it joins at `JOIN`; the
    market and the book are untouched by it. `subset` holds the first five lines, no more. A rising
    market pays every line, and so the market, a steady gain of its Sharpe every day."""
    link, edge, rise, up = MARKET_KINDS[kind]
    sm = strategy_market(seed, link, edge)
    lift = up * float(sm.market.std()) / YEAR**0.5
    lines, market = sm.lines + lift, sm.market + lift
    book, f = sm.book + (1.0 if link is None else link) * lift, sm.first
    if edge:
        own = (book - (link or 0.0) * market) / (SIDE_SWING * SWING)
        traded = np.concatenate(([0.0], np.sign(own[:-1]) * own[1:]))
        book = (link or 0.0) * market + SIDE_SWING * SWING * traded
    if kind.startswith("subset"):
        book = lines[:5].mean(axis=0)
    if rise is not None:
        window = slice(f, f + JOIN)
        lines[3, window] += (math.log1p(rise) - lines[3, window].sum()) / JOIN
    return StrategyMarket(market, book, lines, f), JOIN


def judged(sm: StrategyMarket, join: int) -> judge_market.Read | judge_market.Nothing:
    """The market read of a strategy from its first judged day, line 3 judged from `join` on."""
    f = sm.first
    days = len(sm.book) - f
    lines = [
        judge_market.Line(r[f:], join if i == 3 else 0, days - 1) for i, r in enumerate(sm.lines)
    ]
    return judge_market.read(judge_book.Book((), sm.book[f:]), sm.market[f:], lines)


def apart(got: judge_market.Read | judge_market.Nothing, marks: dict[str, float]) -> bool:
    """What is left after the market's share is sure and is worth having: `left` errors above
    nothing, and at least `MIN_GAIN` a year of the account (22 Dec: a ride's surest leftover was a
    sixth of a hundredth a year). A read that cannot be made is a refusal."""
    return (
        isinstance(got, judge_market.Read)
        and got.after_market_errors >= marks["left"]
        and got.after_market * YEAR >= MIN_GAIN
    )


def earns(got: judge_market.Read | judge_market.Nothing, marks: dict[str, float]) -> bool:
    """The market rung on a read: what is left after the market's share stands `apart`, and after
    the lines held equally stands `left` errors above nothing."""
    return (
        apart(got, marks)
        and isinstance(got, judge_market.Read)
        and got.after_lines_errors >= marks["left"]
    )


Plain = Mapping[int, int]  #: a leveraged or inverse line's column -> its plain index's
NO_GEAR: Plain = MappingProxyType({})  #: no such line in the grid


def _over(closes: NDArray[np.int64]) -> NDArray[np.float64]:
    """Each fund's daily moves with the cash fund's, the last, taken off."""
    moves = np.asarray(closes[1:] / closes[:-1] - 1, dtype=np.float64)
    return moves - moves[:, -1:]


def at_own_risk(
    own: judge_book.Book,
    closes: NDArray[np.int64],
    lines: Sequence[int] | None = None,
    most: float = 1.0,
) -> tuple[judge_market.Read | judge_market.Nothing, float]:
    """The one read of a strategy's book beside the funds' closes (the first fund the market, the
    last the cash fund whose gain comes off all): the funds of `lines` (all, unsaid) held equally
    are set at the book's own risk, never above `most` of full size, so a book holding less than the
    market is not refused for it. The errors after the funds at full size come beside it."""
    over = _over(closes)
    basket = over if lines is None else over[:, list(lines)]
    full = judge_market.read(
        own, over[:, 0], [judge_market.Line(r, 0, len(over) - 1) for r in basket.T]
    )
    held = float(basket.mean(axis=1).std())
    size = 1.0 if held == 0.0 else min(most, float(own.returns.std()) / held)
    held_lines = [judge_market.Line(r * size, 0, len(over) - 1) for r in basket.T]
    got = judge_market.read(own, over[:, 0], held_lines)
    return got, full.after_lines_errors if isinstance(full, judge_market.Read) else float("nan")


def stands_holdings(
    book: judge_book.Book,
    closes: NDArray[np.int64],
    marks: dict[str, float],
    lines: Sequence[int] | None = None,
    most: float = 1.0,
) -> bool:
    """The rung on a strategy's own daily book, the cash fund's gain already off it, beside the
    funds' closes, the funds of `lines` held equally at the book's own risk."""
    own = judge_book.Book((), book.returns[1:])
    return earns(at_own_risk(own, closes, lines, most)[0], marks)


def past_one(
    book: judge_book.Book, closes: NDArray[np.int64], fund: int, marks: dict[str, float]
) -> bool:
    """A strategy of one fund: what is left after the market's share, and again after its share of
    the fund it trades (the same figure when that is the market), each stands `apart`."""
    over, own = _over(closes), judge_book.Book((), book.returns[1:])
    line = [judge_market.Line(over[:, fund], 0, len(over) - 1)]
    reads = [judge_market.read(own, over[:, k], line) for k in sorted({0, fund})]
    return all(apart(got, marks) for got in reads)


@dataclass(frozen=True, kw_only=True)
class Strategy(World):
    """A planted strategy as a world of its ten lines, with its own book and the market beside."""

    sm: StrategyMarket
    join: int  #: the first judged day of line 3


@dataclass(frozen=True)
class Planted:
    """The rung's own planted market of one kind of strategy: the door asks it by seed."""

    kind: str

    def __call__(self, seed: int) -> Strategy:
        """The seed's strategy of this kind, on its lines."""
        sm, join = planted(seed, self.kind)
        swing, prices = np.full(len(sm.book), SWING), np.exp(np.cumsum(sm.lines, axis=1))
        return Strategy(sm.lines, swing, (), prices, sm=sm, join=join)


def stands(world: World, marks: dict[str, float]) -> bool:
    """The rung as the door asks it: a planted strategy on its own book; any other market on the
    luck rung's yesterday-sign book, beside the market's lines held equally."""
    if isinstance(world, Strategy):
        return earns(judged(world.sm, world.join), marks)
    book, _ = sign_book(world)
    lines = world.returns[:, 1:]
    held = [judge_market.Line(r, 0, lines.shape[1] - 1) for r in lines]
    return earns(judge_market.read(book, lines.mean(axis=0), held), marks)


STRATEGY_RUNG = Rung(
    "market", MARKET_MARKS, stands, {f"strategy-{k}": Planted(k) for k in MARKET_KINDS}
)


def plants() -> dict[str, Plant]:
    """The market with no edge, only its own rise, planted from here alone."""
    return {"ride": Plant(None, ride=True)}


def placed() -> Placed:
    """This rung, its place, its column fixed beforehand on seeds 0-199 (a ride passed 2, a double
    and a holder 0, a true 1.0 with a link of 0.3 passed 154, the same after a line's rise or fall)
    and the markets it owns: the ride, and every kind it must refuse."""
    edge, ride = Answer(True, 0.7, 200), Answer(False, 0.95, 200)
    answers = {f"strategy-{k}": edge if k.startswith("edge") else ride for k in MARKET_KINDS}
    owns = {"ride": "market"} | {w: "market" for w, a in answers.items() if not a.passes}
    return Placed(10, STRATEGY_RUNG, answers, owns)


def on_paper(
    book: judge_book.Book,
    held: NDArray[np.int64],
    closes: NDArray[np.int64],
    marks: dict[str, float],
    plain: Plain,
) -> bool:
    """The rung as paper asks it, beside the funds the strategy held on any day, cash left out: a
    leveraged or inverse one read as its `plain` index, held at the book's own risk with no cap."""
    traded = [int(c) for c in np.flatnonzero((held[:, :-1] > 0).any(axis=0))]
    lines = sorted({plain.get(c, c) for c in traded})
    if not lines:
        return False
    if len(lines) == 1:
        return past_one(book, closes, lines[0], marks)
    most = math.inf if plain.keys() & set(traded) else 1.0
    return stands_holdings(book, closes, marks, lines, most)


FEWEST = 3  #: days beside the one kept in front, under which no figure is read


def judged_days(h: Holdings) -> slice:
    """The strategy's days the funds are judged on: from the first it held anything, or could once
    its warm-up was over, for a fund's rise or fall before that is none of its own. The book's day
    before them is kept in front, as every read here takes its moves from the day before."""
    first = int(np.argmax(h.held().any(axis=1)))  #: nothing ever held: its first day
    return slice(max(min(h.warm - 2, first - 1), 0), None)


def holdings(
    h: Holdings, marks: dict[str, float], paper: bool = False, plain: Plain = NO_GEAR
) -> bool:
    """This rung asked of a strategy's own holdings, for a `paper` trial or for real money, which
    needs paper's yes and its book past every fund of the grid held equally, a leveraged or inverse
    one (`plain`) left out."""
    whole, days = h.own_book()[0], judged_days(h)
    if len(whole.returns[days]) <= FEWEST:
        return False
    book = judge_book.Book(whole.equity[days], whole.returns[days])
    if not on_paper(book, h.held()[days], h.closes[days], marks, plain):
        return False
    every = [c for c in range(h.closes.shape[1]) if c not in plain]
    return paper or stands_holdings(book, h.closes[days], marks, every)
