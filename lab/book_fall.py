"""book_fall - A RULE'S BOOK DRAWN AGAIN: how bad could the book of its trades have run?

A rule's BOOK is at most HOLDINGS trades at once, a free place taken at random among the day's
buys; `Held` is one trade of it. Drawn again in blocks to ten years, `judge_book` is the gate:
PASS while the 95th-percentile worst fall is within `Settings.peak_fall`, FAIL above, THIN on
a record too short to draw. Seeded by the rule's name. Pure: the resampling rung
(`lab/montecarlo.py`) and the basket (`lab/basket.py`) both read it.
"""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from desk.command import CAPITAL
from desk.orders import HOLDINGS, Settings
from lab import rung, rung_ci

PATHS = 1000
YEARS, SESSIONS = 10, 252  #: a drawn history is ten years of sessions, whatever the record's length
BOOKS = 10  #: the books drawn from a record; the PATHS paths are shared among them


@dataclass(frozen=True)
class Held:
    """A trade a line held: the session it was bought on (an index) and each day's gain, a part
    of the line's own part (`lab/basket.py`'s days), the first day's from the buy's fill."""

    start: int
    days: tuple[float, ...]


def _book(
    trades: Sequence[Held], length: int, places: int, rng: np.random.Generator
) -> list[float]:
    """One book's days, each a part of the account: at most `places` trades at once, each a
    `places`th of it, a free place taken at random among the day's buys."""
    buys: dict[int, list[Held]] = {}
    for trade in trades:
        buys.setdefault(trade.start, []).append(trade)
    held: list[int] = []  #: the sessions the trades in hand end on
    book = [0.0] * length
    for day in range(length):
        held = [end for end in held if end > day]
        today = buys.get(day, [])
        for pick in rng.choice(len(today), min(len(today), places - len(held)), replace=False):
            trade = today[pick]
            held.append(day + len(trade.days))
            for at, gain in enumerate(trade.days[: length - day]):
                book[day + at] += gain / places
    return book


def worst_fall(
    trades: Sequence[Held], length: int, name: str, places: int = HOLDINGS, paths: int = PATHS
) -> float:
    """The 95th-percentile worst fall of `paths` ten-year histories, drawn in blocks of
    `rung_ci.BLOCK` days from BOOKS books of the record's `length` sessions, seeded by the rule's
    `name`: the same name and trades, the same fall."""
    seed = int(hashlib.sha256(name.encode()).hexdigest()[:8], 16)
    draw = np.random.default_rng(seed)
    size = YEARS * SESSIONS
    blocks, each = -(-size // rung_ci.BLOCK), -(-paths // BOOKS)
    falls: list[float] = []
    for _ in range(BOOKS):
        book = np.array(_book(trades, length, places, draw))
        starts = draw.integers(0, length, (each, blocks, 1))
        days = book[(starts + np.arange(rung_ci.BLOCK)) % length].reshape(each, -1)[:, :size]
        value = np.cumprod(1 + days, axis=1)
        high = np.maximum.accumulate(np.maximum(value, 1), axis=1)
        falls.extend((1 - value / high).max(axis=1))
    return float(np.quantile(falls, 0.95))


def judge_book(
    trades: Sequence[Held], length: int, name: str, places: int = HOLDINGS
) -> tuple[rung.Answer, str]:
    """The rung's answer: PASS when the book's worst fall is within the account's limit, FAIL
    above, THIN on a record too short for `rung_ci.BLOCKS` blocks or with no trade."""
    if not trades or length < rung_ci.BLOCKS * rung_ci.BLOCK:
        return rung.Answer.THIN, f"{len(trades)} trades over {length} sessions: too few to draw"
    fall, limit = worst_fall(trades, length, name, places), float(Settings(CAPITAL).peak_fall)
    why = f"worst fall {fall:.1%} (95th of {PATHS} {YEARS}-year paths), books of {places} places"
    return (rung.Answer.PASS if fall <= limit else rung.Answer.FAIL), f"{why}, limit {limit:.0%}"
