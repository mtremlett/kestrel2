"""block_either - whichever exit comes first: two or three exits joined as one, for a page that
leaves on a price or after so many days, whichever is sooner.

A row has one exit place and one stop. A joined exit fills the exit's with several: it fires when
any part fires, and every part is shown every bar, so one that fired never starves another. Each
setting is named by its part (`average_n`, `days_n`). A new joining is a line of `_JOINED`; its
parts are existing blocks, never a second working of one.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from functools import partial
from operator import lt

from desk.store import Bar
from lab.block_base import DAYS_RANGE, Block, Kind, Spot
from lab.block_oscillators import OSCILLATOR_BLOCKS

#: The parts of each joined exit, its name in a row their `_SAID` words with "or" between. `days`
#: counts the bars seen held, the day of the buy the first.
_JOINED = (("average", "days"), ("ema", "days"), ("average", "rsi", "days"))
_SAID = {
    "average": "close_below_average",
    "ema": "close_under_ema",
    "rsi": "rsi_over",
    "days": "days_held",
}


class Either(Block):
    """Fires when any of its parts fires."""

    def __init__(self, parts: Mapping[str, Spot], **given: object) -> None:
        self._blocks = [
            spot.make(**{param: given[f"{part}_{param}"] for param in spot.params})
            for part, spot in parts.items()
        ]

    def see(self, bar: Bar, holding: bool) -> bool:
        """Shown the next bar, as every part is: whether any fires."""
        fired = [block.see(bar, holding) for block in self._blocks]
        return any(fired)


def table(
    average: Callable[..., Block], ema: Callable[..., Block], days: Callable[..., Block]
) -> Mapping[str, Spot]:
    """The joined exits for `lab.blocks.BLOCKS`, made from the book's own blocks, handed in so a
    frozen row's mark holds their lines there (`lab.card_freeze`)."""
    known = {
        "average": Spot(Kind.EXIT, partial(average, test=lt), {"n": DAYS_RANGE}),
        "ema": Spot(Kind.EXIT, ema, {"n": DAYS_RANGE}),
        "rsi": OSCILLATOR_BLOCKS["rsi_over"],
        "days": Spot(Kind.STOP, days, {"n": DAYS_RANGE}),
    }
    made = {}
    for joined in _JOINED:
        parts = {part: known[part] for part in joined}
        params = {f"{at}_{p}": rng for at, spot in parts.items() for p, rng in spot.params.items()}
        name = "_or_".join(_SAID[part] for part in joined)
        made[name] = Spot(Kind.EXIT, partial(Either, parts), params)
    return made
