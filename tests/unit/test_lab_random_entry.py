"""RB-1154: every answer says how often random buys of the same lengths did as well."""

import re
from datetime import date, timedelta

import numpy as np
from numpy.typing import NDArray

from lab import judge_strategies, judge_told
from lab.judge_book import How
from lab.judge_holdings import Holdings

SAID = re.compile(r"random entries did as well in (\d+\.\d)% of 5,000 draws")


def _said(
    fund: NDArray[np.float64],
    inside: NDArray[np.bool_],
    cash: int = 0,
    fills: NDArray[np.float64] | None = None,
) -> str:
    """The words told beside a strategy that decides on these closes to be in its one fund, `cash`
    in the cash fund, trading at the next close, or at `fills`."""
    closes = np.column_stack([np.rint(fund), np.full(len(fund), 10_000)]).astype(np.int64)
    decided = np.zeros(closes.shape, dtype=np.int64)
    decided[inside, 0], decided[:, 1] = 9000, cash
    how = None
    if fills is not None:
        how = How(fills=np.column_stack([np.rint(fills), closes[:, 1]]).astype(np.int64))
    days = tuple(date(2000, 1, 3) + timedelta(i) for i in range(len(fund)))
    try:
        judge_strategies.register("drawn", closes, decided, warm=1, days=days, how=how)
        return judge_told.told(Holdings("drawn", closes, days), None).words()
    finally:
        judge_strategies.REGISTERED.pop("drawn", None)


def _share(words: str) -> float:
    """The part of the draws, in per cent, that did as well as the rule."""
    found = SAID.search(words)
    assert found, f"no comparison with random entries is told: {words}"
    return float(found[1])


def test_every_answer_is_told_beside_random_entries_of_the_same_length_and_trend() -> None:
    """A fund rises for 600 days and falls for 600, by turns, and every 20th day jumps 2 per cent.
    Held over the jumps alone, almost no draw does as well; held on the days before them, most do.
    Ten-day holds begun by chance while it stands over its 200-day average are no better than
    chance: they look clever only beside buys of any day, or of another length."""
    n = 2400
    day = np.arange(n)
    rng = np.random.default_rng(3)
    moves = np.where(day // 600 % 2 == 0, 0.0015, -0.0015) + rng.normal(0, 0.002, n)
    plain = 1_000_000 * np.exp(np.cumsum(moves))
    jumps = 1_000_000 * np.exp(np.cumsum(moves + np.where(day % 20 == 0, 0.02, 0.0)))
    clever = _said(jumps, day % 20 == 18)
    assert _share(clever) < 1.0
    assert _share(_said(jumps, day % 20 == 17)) > 50.0
    assert _said(jumps, day % 20 == 18) == clever, "the same book is told another figure"
    lower = np.where(day % 20 == 0, 0.97, 1.0) * jumps
    assert _share(_said(jumps, day % 20 == 18, fills=lower)) > 50.0, "not at the prices traded"

    over = np.array([d >= 199 and plain[d] > plain[d - 199 : d + 1].mean() for d in day])
    starts = [d for d in range(200, n - 20, 20) if over[d] and rng.random() < 0.5]
    inside = np.zeros(n, dtype=np.bool_)
    for start in starts:
        inside[start : start + 10] = True
    assert len(starts) > 15
    assert 5.0 < _share(_said(plain, inside)) < 95.0

    assert "random entries: no trade" in _said(plain, np.zeros(n, dtype=np.bool_), cash=9000)
