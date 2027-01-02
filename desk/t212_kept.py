"""t212_kept - WHAT THE TRADING 212 WATCH REMEMBERS of a holding from look to look, as text and
back again, whole: a mind (desk.t212_one) that does not come back as it was kept is refused by name,
and the holding is begun again. No broker, no clock and no file is asked here."""

from __future__ import annotations

import re
from dataclasses import fields, is_dataclass
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from pathlib import Path
from types import NoneType
from typing import Any, get_args, get_origin, get_type_hints

from desk.t212_one import Mind


def packed(value: Any) -> Any:
    """A mind, or any part of one, in what a JSON row can hold."""
    if is_dataclass(value):
        return {f.name: packed(getattr(value, f.name)) for f in fields(value)}
    if isinstance(value, tuple):
        return [packed(one) for one in value]
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, date):  #: a datetime too
        return value.isoformat()
    return str(value) if isinstance(value, Decimal) else value


def unpacked(kept: Any) -> Mind:
    """The mind kept, each field read as the class names its kind."""
    mind: Mind = _read(Mind, kept)
    return mind


def _read(kind: Any, kept: Any) -> Any:
    options = [one for one in get_args(kind) if one is not NoneType]
    if NoneType in get_args(kind):
        return None if kept is None else _read(options[0], kept)
    if get_origin(kind) is tuple:
        parts = [options[0]] * len(kept) if options[-1] is Ellipsis else options
        return tuple(_read(part, one) for part, one in zip(parts, kept, strict=True))
    if is_dataclass(kind):
        #: a row kept before RB-1147 has no `hit`: none, not a mind to refuse
        named = [f.name for f in fields(kind) if f.name != "hit" or f.name in kept]
        hints, made = get_type_hints(kind), {name: kept[name] for name in named}
        whole: Any = kind
        return whole(**{name: _read(hints[name], one) for name, one in made.items()})
    return _plain(kind, kept)


def _plain(kind: Any, kept: Any) -> Any:
    """One value; one that could not be reckoned with (no number, no time zone) is refused."""
    if kind in (date, datetime):
        read = kind.fromisoformat(kept)
        if kind is datetime and read.tzinfo is None:
            raise ValueError(f"{kept!r} has no time zone")
        return read
    if kind is Decimal or issubclass(kind, Enum):
        if kind is Decimal and not Decimal(kept).is_finite():
            raise ValueError(f"{kept!r} is no number")
        return kind(kept)
    if type(kept) is not kind:
        raise ValueError(f"{kept!r} is no {kind.__name__}")
    return kept


def public_leaks(lines: list[str], kept: dict[str, int]) -> list[str]:
    """The changed lines naming a kept fund code, or a kept share count beside 'share'."""
    counts = [re.compile(rf"\b{n}\s+shares?\b", re.I) for n in kept.values()]
    return [x for x in lines if any(code in x for code in kept) or any(c.search(x) for c in counts)]


if __name__ == "__main__":
    import json
    import sys

    _held = json.loads(Path(sys.argv[1]).read_text())  # bounded: his short list
    _diff = sys.stdin.read().splitlines()  # bounded: one diff
    _added = [x[1:] for x in _diff if x.startswith("+")]
    _found = public_leaks(_added, _held)
    sys.stderr.write("\n".join(_found))
    sys.exit(1 if _found else 0)
