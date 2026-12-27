"""A daily rule shown to hourly bars: each hour reads the earlier day's figure only (RB-830)."""

from __future__ import annotations

from bisect import bisect_left
from collections.abc import Sequence
from datetime import date

import numpy as np
from numpy.typing import NDArray

from desk.spans import Timed


def yesterdays(
    hours: Sequence[Timed], days: Sequence[date], figures: Sequence[float]
) -> NDArray[np.float64]:
    """Per hour, the figure of the last listed day before its own UTC day; NaN when none."""
    if len(days) != len(figures):
        raise ValueError(f"{len(days)} days but {len(figures)} daily figures")
    if any(later <= earlier for earlier, later in zip(days, days[1:], strict=False)):
        raise ValueError("daily figures must come one a day, oldest first")
    shown = np.full(len(hours), np.nan)
    for at, bar in enumerate(hours):
        before = bisect_left(days, bar.start.date())
        if before:
            shown[at] = figures[before - 1]
    return shown
