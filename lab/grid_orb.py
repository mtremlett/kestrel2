"""The fast engine's opening-range breakout: every range answered at once on whole arrays."""

import numpy as np
from numpy.typing import NDArray


def opening_range_in(
    highs: NDArray[np.float64],
    lows: NDArray[np.float64],
    closes: NDArray[np.float64],
    days: NDArray[np.int64],
    minutes: NDArray[np.int64],
    bar: int,
    session: int,
    ranges: NDArray[np.int64],
) -> NDArray[np.bool_]:
    """In the market after each bar, one column per range, out by the session's last bar.

    A range is the bars that close by its minutes; the rule enters on the first later close above
    the range's high, sells on a close under its low, may enter again, and is out at the last bar.
    A range that is not whole bars raises.
    """
    for opening in ranges.tolist():
        if opening < bar or opening % bar:
            raise ValueError(f"opening range {opening} minutes is not whole {bar}-minute bars")
    held = np.zeros((closes.size, ranges.size), dtype=np.bool_)
    if closes.size == 0:
        return held
    starts = np.concatenate(([0], np.flatnonzero(days[1:] != days[:-1]) + 1))
    day_of = np.cumsum(np.isin(np.arange(closes.size), starts)) - 1
    not_last = minutes + bar < session
    for column, opening in enumerate(ranges.tolist()):
        in_range = minutes + bar <= opening
        top = np.maximum.reduceat(np.where(in_range, highs, -np.inf), starts)[day_of]
        bottom = np.minimum.reduceat(np.where(in_range, lows, np.inf), starts)[day_of]
        buy = (~in_range) & (closes > top)
        sell = (~in_range) & (closes < bottom)
        last = np.maximum.accumulate(np.where(buy | sell, np.arange(closes.size), -1))
        held[:, column] = (last >= starts[day_of]) & buy[last] & not_last
    return held
