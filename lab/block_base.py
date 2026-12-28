"""block_base - what every building block shares: the kinds of place a block fits, the block's
one interface, and how the registry (`lab.blocks`) holds one with its parameters' ranges."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum

from desk.store import Bar


class Kind(Enum):
    """Where in a rule a block sits."""

    ENTRY = "entry"
    EXIT = "exit"
    STOP = "stop"
    FILTER = "filter"


class Block:
    """Shown each bar with whether the position is held; says whether it fires."""

    @property
    def ready(self) -> bool:
        """Whether a buy may be made now: a stop that could not yet guard it says no."""
        return True

    def see(self, bar: Bar, holding: bool) -> bool:
        """Shown the next bar: whether the block fires."""
        raise NotImplementedError


@dataclass(frozen=True)
class Param:
    """One parameter a block takes: its type and the closed range it must lie in."""

    kind: type[int] | type[Decimal]
    low: int | Decimal  #: a Decimal where the least is a fraction (a stop's width)
    high: int


DAYS_RANGE = Param(int, 2, 400)  #: the one range of a block's days (`n`), 2 to 400 bars


@dataclass(frozen=True)
class Spot:
    """A block as the registry holds it: the kind of place it fits, its class, its parameters
    in the order its constructor takes them."""

    kind: Kind
    make: Callable[..., Block]
    params: Mapping[str, Param]


class TimeStop(Block):
    """Fires once the position has been seen held for `n` bars, however it stands."""

    def __init__(self, n: int) -> None:
        self._n, self._held = n, 0

    def see(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002 - the one interface of every block
        """Shown the next bar: whether the block fires."""
        self._held = self._held + 1 if holding else 0
        return self._held >= self._n
