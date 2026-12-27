"""judge_rung_span - the span rung of the new ladder (root-blocker row 279): a market with a
session that every one of its lines lacks (its last, its first or one in the middle) is refused, and
so is one with a line that lacks a session since its own first, beside others that have it. A
strategy's days are set against New York's calendar to the day they are due (RB-1056). Its column is
frozen in `placed()`."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

import numpy as np
from numpy.typing import NDArray

from desk import venues
from lab import history_bars
from lab.judge_holdings import Holdings
from lab.judge_rung import Answer, Placed, Rung
from lab.worlds import YEAR, Plant, World, make

ONE_HOLE_AT = (3, 12 * YEAR)  #: the line and the session of the planted hole in one line alone


def one_hole(seed: int) -> World:
    """A market with no edge, whole but for one session one line lacks, as no reader mended it."""
    world = make(seed, Plant(None))
    prices = world.prices.copy()
    prices[ONE_HOLE_AT] = np.nan
    return replace(world, prices=prices)


SPANNED = {w: Plant(None, fault=w) for w in ("short", "late", "holed")} | {"edge-1.0": Plant(1.0)}
SPAN_MARKETS: dict[str, Plant | Callable[[int], World]] = {**SPANNED, "one-hole": one_hole}


def lacking(prices: NDArray[np.float64]) -> int:
    """The sessions (a column each) that every line lacks (NaN), or that any one lacks after its
    own first price: a line may begin late, never stop."""
    priced = ~np.isnan(prices)
    begun = np.logical_or.accumulate(priced, axis=1)
    return int((~priced.any(axis=0) | (begun & ~priced).any(axis=0)).sum())


def stands(prices: NDArray[np.float64], marks: dict[str, float]) -> bool:
    """Passes only when no more sessions than the mark are lacked."""
    return lacking(prices) <= marks["lacked"]


def spans(world: World, marks: dict[str, float]) -> bool:
    """A planted market's prices, judged by `stands`."""
    return stands(world.prices, marks)


def lacked(h: Holdings) -> int:
    """The sessions a strategy's whole history lacks: those of its grid with no price for a line it
    holds from the day it first does, or for any line at all, and those of New York's calendar, from
    its first day to the day due, that its grid has not. Due is the last day a sealed door gives, or
    its own last where that is later. Days not told cannot be set against any calendar."""
    whole = h.whole
    if len(whole.days) != len(whole.closes):
        raise ValueError(f"{h.name}: {len(whole.days)} days told for {len(whole.closes)} closes")
    prices = np.where(whole.closes > 0, whole.closes, np.nan).T
    held = np.logical_or.accumulate(whole.held().T > 0, axis=1)
    holes = np.isnan(prices)
    due = venues.sessions("US", whole.days[0], max(whole.days[-1], history_bars.SEALED_TO))
    gone = len(set(due) - set(whole.days))
    return int((holes.all(axis=0) | (holes & held).any(axis=0)).sum()) + gone


def holdings(h: Holdings, marks: dict[str, float]) -> bool:
    """This rung asked of a strategy's closes: a close of nothing is a session lacked."""
    return lacked(h) <= marks["lacked"]


SPAN_RUNG = Rung("span", (("lacked", 0.0),), spans, SPAN_MARKETS)


def placed() -> Placed:
    """This rung, its place (first: it reads only where prices are), its frozen answers and the
    markets it owns."""
    answers = {w: Answer(w == "edge-1.0", 1.0, 5) for w in SPAN_MARKETS}
    return Placed(0, SPAN_RUNG, answers, {w: "span" for w in SPAN_MARKETS if w != "edge-1.0"})
