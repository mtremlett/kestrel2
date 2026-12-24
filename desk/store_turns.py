"""store_turns - WHAT THE STORE FILL HAS ASKED A LINE FOR, BY SESSION (22 Dec; his 20 Dec "all
tickers need to have all timeframes complete"): whether a line's ask has had its turn, and the
marking of it, told which kind of ask finished. A new kind of ask is added here, never as another
mend to `desk/store_fill.py`. Each kind has its own turn (22 Dec: a batch with room for the
newest bars only used up the older ask's turn too). The record kept is
`notes["asked"][name] = "to <last session>"` for the newest, under `name + " older"` the older."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import date
from typing import Any

NEWEST, OLDER = "newest", "older"  #: the newest bars; the older ones back to a source's depth
ASK_KINDS = (NEWEST, OLDER)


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
