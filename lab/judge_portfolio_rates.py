"""judge_portfolio_rates - WHAT THE PORTFOLIO'S JUDGE SAYS OF PORTFOLIOS WHOSE WORTH IS KNOWN,
`python -m lab.judge_portfolio_rates`: ten strategies a pool, 25 years, each its own
planted market and costs (`judge_planted`), beside one common market of a yearly Sharpe of 0.5. The
kinds, seeds and counts were fixed before the first run, which took about five minutes on one core.
It reads no price, keeps nothing and judges no strategy."""

from __future__ import annotations

import sys
from collections import Counter
from collections.abc import Callable

import numpy as np

from lab import judge_book, judge_portfolio, judge_tries
from lab.judge_planted import PLANTED_CAPITAL, PLANTED_YEARS, planted_market
from lab.judge_portfolio import Days, Plain, Read, Said
from lab.worlds import SWING, YEAR

DAYS, POOL = PLANTED_YEARS * YEAR, 10
WEAK, STRONG, MARKET = 0.4, 1.0, 0.5  #: yearly Sharpes planted


def _drawn(seed: tuple[int, ...], sharpe: float) -> Days:
    """Days of ordinary moves with this yearly Sharpe planted in their mean."""
    draws = np.random.default_rng(seed).standard_normal(DAYS)
    return np.asarray(SWING * (draws + sharpe / YEAR**0.5), dtype=np.float64)


def plain(pool: int) -> Plain:
    """The pool's common market, also every fund held equally, and the 200-day rule on it."""
    market = _drawn((pool, 7), MARKET)
    known = np.concatenate(([1.0], np.cumprod(1 + market)[:-1]))
    return Plain(market, market, judge_portfolio.over_average(market, known))


def _own(pool: int, i: int, sharpe: float) -> Days:
    """Strategy `i` of the pool on a market of its own; a weak one is drawn again while it passes
    luck's mark alone, so none of its pool does."""
    for again in range(100):
        got = planted_market(1_000_000 + pool * 10_000 + i * 100 + again, sharpe).book.returns
        if sharpe != WEAK or judge_portfolio.errors(got) < judge_tries.FLOOR_MARK:
            return got
    raise ValueError(f"pool {pool}, strategy {i}: every draw passes alone")


def edges(*sharpes: float) -> Callable[[int], dict[str, Days]]:
    """A pool of strategies of these yearly Sharpes, each on a market of its own."""
    return lambda pool: {f"{s} no. {i}": _own(pool, i, s) for i, s in enumerate(sharpes)}


def rides(pool: int) -> dict[str, Days]:
    """Ten that hold the one market in turns of a quarter, each starting on a day of its own."""
    closes = np.rint(1e6 * np.cumprod(1 + plain(pool).market)).astype(np.int64)[:, None]
    out = {}
    for i, shift in enumerate(np.random.default_rng((pool, 8)).integers(0, YEAR // 2, POOL)):
        on = (np.arange(DAYS) + shift) % (YEAR // 2) < YEAR // 4
        held = np.where(on, judge_book.TAKEN, 0).astype(np.int64)[:, None]
        book = judge_book.run(closes, held, PLANTED_CAPITAL, judge_book.Costs())
        out[f"ride {i}"] = book.returns
    return out


def copies(pool: int) -> dict[str, Days]:
    """One weak edge ten times over."""
    return dict.fromkeys(map("copy {}".format, range(POOL)), _own(pool, 0, WEAK))


POOLS_OF: dict[str, tuple[Callable[[int], dict[str, Days]], int]] = {  #: each kind and its pools
    "10 weak edges": (edges(*[WEAK] * POOL), 100),
    "10 with no edge": (edges(*[0.0] * POOL), 200),
    "10 rides": (rides, 200),
    "10 copies of one weak edge": (copies, 100),
    "9 with no edge, 1 strong": (edges(STRONG, *[0.0] * (POOL - 1)), 100),
}


def tell(kind: str, got: list[Read]) -> str:
    """One kind's answers, its middle figures, and who a pass was told to rest on."""
    said = Counter(one.said for one in got)
    of = " ".join(
        f"{name} {np.median([getattr(one, name) for one in got]):.2f}"
        for name in ("errors", "past_market", "past_holding", "past_rule", "bets")
    )
    rests = Counter(n.split()[0] for one in got if one.said is Said.ONE_BET for n in one.rests_on)
    return (
        f"{kind}: " + ", ".join(f"{s.value} {said[s]}" for s in Said) + f" of {len(got)}; "
        f"middle {of}; rests on {dict(rests) or 'none'}"
    )


if __name__ == "__main__":
    for named, (make, pools) in POOLS_OF.items():
        every = [judge_portfolio.judge(make(p), plain(p)) for p in range(pools)]
        sys.stdout.write(tell(named, every) + "\n")
