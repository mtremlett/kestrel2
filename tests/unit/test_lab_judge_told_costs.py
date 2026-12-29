"""Each answer's words tell the gain over cash before every cost and after, the costs assumed."""

import re
from datetime import date, timedelta

import numpy as np
import pytest
from numpy.typing import NDArray

from lab import judge_strategies, judge_told
from lab.judge_holdings import Holdings

DAYS = 1200
SAID = re.compile(
    r"([+-]\d+\.\d\d)% a year before costs, ([+-]\d+\.\d\d)% after, "
    r"costs took (-?\d+\.\d\d)% a year"
)


def _gains(fund: NDArray[np.float64], inside: NDArray[np.bool_]) -> tuple[float, float]:
    """The two gains told beside a rule that is nine tenths in its one fund on the days `inside`."""
    closes = np.column_stack([np.rint(fund), np.full(DAYS, 10_000)]).astype(np.int64)
    decided = np.zeros(closes.shape, dtype=np.int64)
    decided[inside, 0] = 9000
    days = tuple(date(2000, 1, 3) + timedelta(n) for n in range(DAYS))
    try:
        judge_strategies.register("planted", closes, decided, warm=1, days=days)
        words = judge_told.told(Holdings("planted", closes, days), None).words()
    finally:
        judge_strategies.REGISTERED.pop("planted", None)
    found = SAID.search(words)
    assert found, f"no gain before and after costs is told: {words}"
    assert "assumed" in words
    assert float(found[3]) == pytest.approx(float(found[1]) - float(found[2]), abs=0.011)
    return float(found[1]), float(found[2])


def test_every_answer_tells_its_gain_before_and_after_costs_and_that_they_are_assumed() -> None:
    """120 trades of nine tenths of the account in 1,200 days cost 4.5 per cent a year."""
    day = np.arange(DAYS)
    often, once = day % 20 < 10, day >= 0
    level = np.where(day % 2 == 0, 1_000_000.0, 1_000_100.0)
    rising = 1_000_000 * 1.0005**day
    assert _gains(level, often) == pytest.approx((0.0, -4.51), abs=0.03)
    assert _gains(rising, often) == pytest.approx((5.63, 1.13), abs=0.03)
    assert _gains(rising, once) == pytest.approx((11.51, 11.49), abs=0.03)
    nobody = Holdings("nobody", np.ones((3, 2), dtype=np.int64), ())
    unbooked = judge_told.told(nobody, None).words()
    assert "before and after costs unread" in unbooked and "(no book:" in unbooked
