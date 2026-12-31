"""A paying London fund's copy with dividends in, made of the desk's own price: from the free
archive only the dividend is taken, as the share it makes of that day's plain close (RB-1215)."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from pathlib import Path

from desk import bars, store
from desk.lines import Line
from desk.store import Bar
from lab import universe_london

Answers = Mapping[Line, tuple[Bar, ...] | store.Refused]


def _own(root: Path, line: Line) -> tuple[Bar, ...]:
    try:
        return tuple(bars.daily(root / bars.LIVE, line))
    except (LookupError, FileNotFoundError):
        return ()


def _raised(own: Bar, full: Bar, plain: Bar) -> Bar:
    share = full.close / plain.close
    prices = (own.open, own.high, own.low, own.close)
    opened, high, low, close = (price * share for price in prices)
    return replace(own, open=opened, high=high, low=low, close=close)


def at_own_price(
    root: Path, answers: Answers, plainly: Callable[[Sequence[Line]], Answers]
) -> tuple[Answers, str]:
    """Each answer with dividends in, restated on the desk's own price of each day that the desk
    and both of the archive's answers hold. Where the desk has no price the archive is not asked
    again, and there or where it refuses its plain prices the answer stands as it came. Beside them,
    what to say: each line whose plain prices were refused, and why."""
    held: dict[Line, tuple[Line, tuple[Bar, ...]]] = {}
    for twin, answer in answers.items():
        symbol, _ = universe_london.plain_of(twin)
        line = replace(twin, symbol=symbol, adjusted=False)
        if not isinstance(answer, store.Refused) and (own := _own(root, line)):
            held[twin] = line, own
    plains = plainly([line for line, _ in held.values()])
    made, said = dict(answers), ""
    for twin, (line, own) in held.items():
        full, plain = answers[twin], plains[line]
        if isinstance(plain, store.Refused):
            said += f"; {line.symbol}: plain prices refused ({plain.reason})"
        if isinstance(full, store.Refused) or isinstance(plain, store.Refused):
            continue
        fulls, closes = {b.day: b for b in full}, {b.day: b for b in plain}
        made[twin] = tuple(
            _raised(bar, fulls[bar.day], closes[bar.day])
            for bar in own
            if bar.day in fulls and bar.day in closes
        )
    return made, said
