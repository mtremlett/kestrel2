"""judge_inputs - IS A LINE'S DAILY PRICE ONE UNIT, or why not (PLUMB 2a-i).

A line whose prices turn from pounds to pence, or sit one day in pence, or fall by a split nobody
recorded, scores a lie (13 Dec: the London Stock Exchange Group, -4.70 standard errors on its pence
days, 0.15 on mended ones). `refusal` reads one line's closes and its recorded splits and names
the first day, and the two prices, that cannot be one unit; it knows nothing of the ladder."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

UNIT_JUMP = 20  #: an overnight move of this many times, up or down, is two units
FALSE_SPLITS = (2, 3, 4, 5, 10)  #: the shares-for-one splits a fall can be mistaken for
WITHIN = 0.02  #: how near a split's price ratio a move must be to count as that split


@dataclass(frozen=True)
class Refusal:
    """The line is not fit: the day, the two closes either side of it, and why."""

    day: str
    before: float
    after: float
    why: str

    def __str__(self) -> str:
        """The refusal in words, with the day and both prices."""
        return f"{self.day}: {self.before} to {self.after}, {self.why}"


def _near(move: float, ratio: float) -> bool:
    """Whether a price move is within WITHIN of a split's price ratio."""
    return abs(move / ratio - 1) <= WITHIN


def refusal(
    days: Sequence[str], closes: Sequence[float], splits: Mapping[str, int]
) -> Refusal | None:
    """The first day the line's closes cannot be one unit, or None when it is fit.

    `splits` maps a day to the shares gained for one held (2 is two-for-one) and explains a move
    on that day to its price ratio; any other move of 20 times or more, or within 2% of a 2, 3, 4,
    5 or 10-for-1 fall, is refused."""
    if len(days) != len(closes):
        raise ValueError(f"{len(days)} days but {len(closes)} closes")
    for day, before, after in zip(days[1:], closes, closes[1:], strict=False):
        move = after / before
        recorded = splits.get(day)
        if recorded is not None and _near(move, 1 / recorded):
            continue
        if move >= UNIT_JUMP or move <= 1 / UNIT_JUMP:
            return Refusal(day, before, after, f"a move of {move:g} times is two units")
        for ratio in FALSE_SPLITS:
            if _near(move, 1 / ratio):
                return Refusal(day, before, after, f"a {ratio}-for-1 split nobody recorded")
    return None
