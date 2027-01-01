"""store_turns - WHAT THE STORE FILL HAS ASKED A LINE FOR, BY SESSION (22 Dec; his 20 Dec "all
tickers need to have all timeframes complete"): whether a line's ask has had its turn, and the
marking of it, told which kind of ask finished. A new kind of ask is added here, never as another
mend to `desk/store_fill.py`. Each kind has its own turn (22 Dec: a batch with room for the
newest bars only used up the older ask's turn too). The record kept is
`notes["asked"][name] = "to <last session>"` for the newest, under `name + " older"` the older."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import date
from typing import Any, Protocol, TypeVar

NEWEST, OLDER = "newest", "older"  #: the newest bars; the older ones back to a source's depth
ASK_KINDS = (NEWEST, OLDER)


class _Asked(Protocol):
    @property
    def frame(self) -> str:
        """The timeframe asked."""


Framed = TypeVar("Framed", bound=_Asked)


def _known(kinds: Iterable[str]) -> None:
    """Each kind named is one this home keeps, and one at least is named: else a fault."""
    told = list(kinds)
    if not told or any(k not in ASK_KINDS for k in told):
        raise ValueError(f"a turn is kept only for a told kind of ask, of {ASK_KINDS}: told {told}")


def _key(kind: str, name: str) -> str:
    """Where `name`'s turn of `kind` is kept: the newest bars under the name, as before kinds."""
    return name if kind == NEWEST else f"{name} {kind}"


def taken(notes: Mapping[str, Any], kind: str, name: str, last: date) -> bool:
    """Whether `name`'s ask of `kind` has had its turn for the session `last`, each kind its own."""
    _known([kind])
    return bool(notes["asked"].get(_key(kind, name)) == f"to {last}")


def mark(notes: dict[str, Any], kinds: Iterable[str], name: str, last: date) -> None:
    """`name`'s finished asks, of `kinds`, have had their turn for the session `last`."""
    told = list(kinds)
    _known(told)
    for kind in told:
        notes["asked"][_key(kind, name)] = f"to {last}"


def in_turns(out: list[tuple[tuple[int, int, int, str], Framed]]) -> list[Framed]:
    """Inside a tier each timeframe asked has a turn before any has a second: a 1m never waits
    behind every line's 30m (22 Dec: AAL's 1m, 2m, 10m ten days behind)."""
    turns, ranked = dict[tuple[int, str], int](), list[tuple[tuple[Any, ...], Framed]]()
    for (tier, *rest), want in sorted(out, key=lambda x: x[0]):
        turns[tier, want.frame] = turn = turns.get((tier, want.frame), -1) + 1
        ranked.append(((tier, turn, *rest), want))
    return [want for _, want in sorted(ranked, key=lambda x: x[0])]
