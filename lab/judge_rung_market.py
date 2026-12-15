"""judge_rung_market - the market rung of the new ladder: what is left of the daily book after the
market's share, and again after its own lines held equally, must each stand 2 widened errors above
nothing, both read on the days the lines are judged. Its column is frozen in `sided()`."""

from __future__ import annotations

import math

import numpy as np

from lab import judge_book, judge_market
from lab.judge_rung import Answer, Sided
from lab.worlds import SIDE_SWING, SWING, YEAR, StrategyMarket, strategy_market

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


def earns(got: judge_market.Read | judge_market.Nothing, marks: dict[str, float]) -> bool:
    """The market rung on a read: what is left after the market's share and after the lines held
    equally each stands `left` errors above nothing; a read that cannot be made is a refusal."""
    return (
        isinstance(got, judge_market.Read)
        and got.after_market_errors >= marks["left"]
        and got.after_lines_errors >= marks["left"]
    )


def passes(kind: str, seeds: range) -> int:
    """How many of the markets of `seeds` of a planted kind the rung passes."""
    marks = dict(MARKET_MARKS)
    return sum(earns(judged(*planted(s, kind)), marks) for s in seeds)


def sided() -> Sided:
    """This rung's column, fixed beforehand on seeds 0-199 (a ride passed 2, a double and a holder
    0, a true 1.0 with a link of 0.3 passed 154, the same after a line's rise or fall)."""
    answers = {k: Answer(False, 0.95, 200) for k in MARKET_KINDS if not k.startswith("edge")}
    answers |= {k: Answer(True, 0.7, 200) for k in MARKET_KINDS if k.startswith("edge")}
    return Sided("yardstick", (MARKET_MARKS, answers), {"ride": "yardstick"})
