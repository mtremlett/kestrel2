"""judge_rung_market - the market rung of the new ladder: what is left of the daily book after the
market's share, and again after its own lines held equally, must each stand 2 widened errors above
nothing, both read on the days the lines are judged. Its column is frozen in `placed()`.

The market is the grid's first fund, traded or not. A strategy's book must stand beside every fund
of the grid held equally, as it always has, and beside the funds it traded itself: past its share of
them all together, and, of two or more, past them held equally and as it held them (RB-506). Asked
alike for paper and for real money."""

from __future__ import annotations

import math
from dataclasses import dataclass
from statistics import NormalDist

import numpy as np
from numpy.typing import NDArray

from lab import judge_book, judge_luck, judge_market
from lab.judge_holdings import Holdings
from lab.judge_rung import Answer, Placed, Rung
from lab.judge_rung_luck import sign_book
from lab.judge_rung_survival import MIN_GAIN
from lab.worlds import SIDE_SWING, SWING, YEAR, Plant, StrategyMarket, World, strategy_market

MARKET_MARKS = (
    ("left", 2.0),
)  #: widened errors above nothing, after the market and after the lines
#: the least the rung asks of a strategy, 5% over the 33 cards first filed (O742); a real one is
#: asked what the count of all ever tried comes to (`judge_catalogue_tries.real_money`)
BATCH_MARK = NormalDist().inv_cdf(1 - 0.05 / 33)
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


def _over(closes: NDArray[np.int64]) -> NDArray[np.float64]:
    """Each fund's daily moves with the cash fund's, the last, taken off."""
    moves = np.asarray(closes[1:] / closes[:-1] - 1, dtype=np.float64)
    return moves - moves[:, -1:]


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


FEWEST = 3  #: days beside the one kept in front, under which no figure is read


TOKEN = 100  #: a hundredth of the account (of 10,000) or less, held, is a token and starts nothing


def judged_days(h: Holdings) -> slice:
    """The strategy's days the funds are judged on: from the first it held more than a token, or
    could once its warm-up was over, for a fund's rise or fall before that is none of its own. The
    book's day before them is kept in front, as every read takes its moves from the day before."""
    first = int(np.argmax(h.held().sum(axis=1) > TOKEN))  #: nothing real held: its first day
    return slice(max(min(h.warm - 2, first - 1), 0), None)


def left(h: Holdings) -> tuple[float, float] | None:
    """What is left of a strategy's book once SPY and every fund it held are taken off together:
    its widened errors from nothing and its gain a year; None where nothing can be read."""
    whole, days = h.own_book()[0], judged_days(h)
    if len(whole.returns[days]) <= FEWEST:
        return None
    held, closes = h.held()[days], h.closes[days]
    own = whole.returns[days][1:]
    used = [c for c in range(held.shape[1] - 1) if (held[:, c] > 0).any()]
    if not used:
        return None
    funds = _over(closes)[:, sorted({0, *used})]
    shares = np.linalg.lstsq(funds - funds.mean(axis=0), own - own.mean(), rcond=None)[0]
    alone = own - funds @ shares
    if not np.ptp(alone) > 1e-12:  #: nothing of its own moves: nothing to stand on
        return None
    return judge_luck.stand(alone), float(alone.mean()) * YEAR


def holdings(h: Holdings, marks: dict[str, float]) -> bool:
    """This rung asked of a strategy's own holdings, the one proof (his 23 Dec, O742): what is left
    of its book once SPY, the first fund, and every fund it held are taken off together stands its
    mark of errors above nothing, never under `BATCH_MARK`, and is at least `MIN_GAIN` a year. A
    fixed mix of them has nothing left; a book in more than one of them is not asked to beat holding
    them at its risk."""
    got = left(h)
    return got is not None and got[0] >= max(marks["left"], BATCH_MARK) and got[1] >= MIN_GAIN
