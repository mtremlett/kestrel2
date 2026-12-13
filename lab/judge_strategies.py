"""judge_strategies - THE FOUR TREND THE_FOUR, WRITTEN DOWN AS PLAIN HOLDINGS before any result.

Each reads the closes (whole pence, a day by the ten broad kinds of `universe_parts.BROAD`, cash the
last) and says what it holds: basis points of the account a kind, the rest idle in cash. A rule
decides at a close from that close and the days before it, and the book holds it from the next
session (`held`), so no holding up to a day moves when later days are added. Every setting is ours,
each rule's author trades month-ends and we decide at every close. No real price is judged here."""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
from numpy.typing import NDArray

from lab.judge_book import FULL
from lab.universe_parts import BROAD

Grid = NDArray[np.int64]
KINDS = len(BROAD)
RISKY = KINDS - 1  #: every kind but the last, cash
BLEND, DUAL, RANK, AVERAGE = (
    (21, 63, 252),
    252,
    (63, 126, 252),
    210,
)  #: sessions: 1, 3, 12, 10 months


def _past(closes: Grid, lag: int) -> Grid:
    """Each day's close `lag` sessions ago; the first `lag` days have none and read as 0."""
    out = np.zeros_like(closes)
    out[lag:] = closes[:-lag]
    return out


def trend_blend(closes: Grid) -> Grid:
    """Hurst, Ooi and Pedersen, 'A Century of Evidence on Trend-Following' (2017): a risky kind gets
    a ninth of the account, by the share of the 1-, 3- and 12-month looks that show it up."""
    looks = [_past(closes, lag)[:, :RISKY] for lag in BLEND]
    up = np.sum([(closes[:, :RISKY] > past) & (past > 0) for past in looks], axis=0, dtype=np.int64)
    return _padded(up * FULL // (len(BLEND) * RISKY))


def dual_momentum(closes: Grid) -> Grid:
    """Antonacci, 'Dual Momentum Investing' (2014): when US shares beat cash over 12 months, all of
    the better of US and other developed shares; otherwise cash (ours, not his bonds)."""
    past, held = _past(closes, DUAL), np.zeros(closes.shape, dtype=np.int64)
    for day in np.flatnonzero((past > 0).all(axis=1)):
        gain = closes[day] / past[day]
        best = 0 if gain[0] >= gain[1] else 1
        held[day, best] = FULL if gain[0] > gain[RISKY] else 0
    return held


def asset_ranking(closes: Grid) -> Grid:
    """Faber, 'A Quantitative Approach to Tactical Asset Allocation' (2007), relative strength: the
    three risky kinds of best summed 3-, 6- and 12-month growth, a third each; ties, the first."""
    held = np.zeros(closes.shape, dtype=np.int64)
    pasts = [_past(closes, lag) for lag in RANK]
    for day in np.flatnonzero((pasts[-1] > 0).all(axis=1)):
        score = sum(closes[day, :RISKY] / past[day, :RISKY] for past in pasts)
        held[day, np.argsort(-score, kind="stable")[:3]] = FULL // 3
    return held


def ten_month_average(closes: Grid) -> Grid:
    """Faber (2007), timing: a risky kind is held, a ninth of the account, while its close is over
    its own average of the last 210 sessions, today's included; otherwise its share is cash."""
    total = np.vstack([np.zeros((1, KINDS), dtype=np.int64), np.cumsum(closes, axis=0)])
    day = np.arange(len(closes))
    up = (closes * AVERAGE > total[day + 1] - total[np.maximum(day + 1 - AVERAGE, 0)]) & (
        day >= AVERAGE - 1
    )[:, None]
    return _padded(up[:, :RISKY] * (FULL // RISKY))


def _padded(risky: Grid) -> Grid:
    """The risky kinds' weights with the cash column held at nothing."""
    return np.hstack([risky, np.zeros((len(risky), 1), dtype=np.int64)]).astype(np.int64)


THE_FOUR: dict[str, Callable[[Grid], Grid]] = {
    "trend blend": trend_blend,
    "dual momentum": dual_momentum,
    "asset-class ranking": asset_ranking,
    "ten-month average": ten_month_average,
}


def held(name: str, closes: Grid) -> Grid:
    """What the book holds each day: yesterday's decision, the first day nothing. Refused unless
    `closes` are whole pence of at least one session for each of the ten kinds."""
    if (
        closes.ndim != 2
        or closes.shape[1] != KINDS
        or closes.dtype != np.int64
        or (closes < 1).any()
    ):
        raise ValueError(
            f"{name}: closes must be whole pence, one column a kind of {KINDS}: {closes.shape}"
        )
    return np.vstack([np.zeros((1, KINDS), dtype=np.int64), THE_FOUR[name](closes)[:-1]])
