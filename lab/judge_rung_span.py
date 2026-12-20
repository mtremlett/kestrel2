"""judge_rung_span - the span rung of the new ladder (root-blocker row 279): a market with a
session that every one of its lines lacks (its last, its first or one in the middle) is refused.
Its column is frozen in `placed()`."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from lab.judge_holdings import Holdings
from lab.judge_rung import Answer, Placed, Rung
from lab.worlds import Plant, World

SPANNED = {w: Plant(None, fault=w) for w in ("short", "late", "holed")} | {"edge-1.0": Plant(1.0)}


def stands(prices: NDArray[np.float64], marks: dict[str, float]) -> bool:
    """Passes only when no more sessions than the mark are lacked (NaN) by every line at once."""
    return int(np.isnan(prices).all(axis=0).sum()) <= marks["lacked"]


def spans(world: World, marks: dict[str, float]) -> bool:
    """A planted market's prices, judged by `stands`."""
    return stands(world.prices, marks)


def holdings(h: Holdings, marks: dict[str, float]) -> bool:
    """This rung asked of a strategy's closes: a close of nothing is a session lacked."""
    return stands(np.where(h.closes > 0, h.closes, np.nan).T, marks)


SPAN_RUNG = Rung("span", (("lacked", 0.0),), spans, SPANNED)


def placed() -> Placed:
    """This rung, its place (first: it reads only where prices are), its frozen answers and the
    markets it owns."""
    answers = {w: Answer(w == "edge-1.0", 1.0, 5) for w in SPANNED}
    return Placed(0, SPAN_RUNG, answers, {w: "span" for w in SPANNED if w != "edge-1.0"})
