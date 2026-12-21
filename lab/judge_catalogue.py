"""judge_catalogue - A CATALOGUE RULE AS THE BOARD'S PLAIN HOLDINGS.

A rule of the research catalogue speaks of one line; here it is run on each of the board's ten
funds (the cash fund last) by the ladder's one way of running a rule on a line (`lab.cell`), and
what it holds after each close becomes a ninth of the account in each risky fund it is in, nothing
in cash, the rest idle. A day's holding reads that day and the days before it only. A name the book
lacks, and a rule the funds' daily bars cannot feed, is refused by its name with the reason."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from numpy.typing import NDArray

from desk.lines import LINES
from desk.store import Bar
from lab import cell, rulebook
from lab.judge_book import FULL
from lab.judge_strategies import KINDS, RISKY
from lab.spec import Holding, Reads


class Unfed(ValueError):
    """A rule the funds' daily bars cannot feed: skipped by name, never a fault inside the rule."""


def refusal(name: str) -> str | None:
    """Why the funds' daily bars cannot feed the rule, or None."""
    if name not in rulebook.daily():
        return "it is not a rule of the book on daily bars"
    spec = rulebook.specs().get(name)
    if spec is None:
        return None
    if spec.reads is not Reads.OWN:
        return f"it reads {spec.reads.value} bars, not a fund's own"
    if spec.holding is not Holding.NEXT_OPEN:
        return f"it is held {spec.holding.value}, not from one close to a later one"
    return None


def decided(name: str, funds: Sequence[Sequence[Bar]]) -> NDArray[np.int64]:
    """A day by fund grid of basis points of the account: a ninth in each risky fund the rule is in
    after that close, the cash fund never held."""
    if len(funds) != KINDS:
        raise Unfed(f"{name}: {len(funds)} funds, the board has {KINDS}")
    if (why := refusal(name)) is not None:
        raise Unfed(f"{name} is refused: {why}")
    held = np.zeros((len(funds[0]), KINDS), dtype=np.int64)
    for fund, bars in enumerate(funds[:RISKY]):
        if len(bars) != len(held):
            raise Unfed(f"{name}: fund {fund} has {len(bars)} days, not {len(held)}")
        at = cell.Cell(name, LINES[0], bars[0].day, bars[-1].day)
        held[:, fund] = np.array(cell._held(at, bars), dtype=np.int64) * (FULL // RISKY)
    return held
