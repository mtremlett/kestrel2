"""judge_crash - WHAT A NAMED CRASH, OR A NIGHT'S GAP, COST against the whole capital given.

A crash is a named span of the book's days. Its fall is the worst drop of the account's close from
the highest it stood at since the close before the span began, in pence and as a share of the whole
capital the strategy was given, never of what it held: a smaller size would only loosen the figure.
A crash the strategy could not trade through (it was not yet trading, or the history a decision
needs was not there) is untested, with why, never a fall of nothing. A gap of a size over one night
costs each day's holdings that share, read against the same capital. It sees the book alone. The
limit, the answers and the pass or refusal are another card's."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from lab import judge_book


@dataclass(frozen=True)
class Crash:
    """A named crash: its first and last day, counted, an index into the book's days."""

    name: str
    first: int
    last: int


@dataclass(frozen=True)
class Fall:
    """The worst fall in a crash: whole pence, and as a share of the whole capital given."""

    name: str
    pence: int
    share: float


@dataclass(frozen=True)
class Untested:
    """A crash the strategy could not trade through, and why."""

    name: str
    why: str


def falls(
    book: judge_book.Book,
    capital: int,
    crashes: Sequence[Crash],
    trading_from: int,
    history: int,
) -> list[Fall | Untested]:
    """Each crash's worst fall against `capital` pence, or untested when it began before the first
    day held (`trading_from`) or before the `history` days a decision needs; a span off the book's
    days is a ValueError naming it."""
    if capital < 1:
        raise ValueError(f"capital must be positive pence: {capital}")
    equity = book.equity
    out: list[Fall | Untested] = []
    for crash in crashes:
        if not 0 <= crash.first <= crash.last < len(equity):
            raise ValueError(f"crash {crash.name}: {crash.first}..{crash.last} of {len(equity)}")
        if crash.first < trading_from:
            why = f"began day {crash.first}, before trading, day {trading_from}"
            out.append(Untested(crash.name, why))
        elif crash.first < history:
            why = f"began day {crash.first}, before {history} days of history"
            out.append(Untested(crash.name, why))
        else:
            peak = equity[crash.first - 1] if crash.first else capital
            worst = 0
            for close in equity[crash.first : crash.last + 1]:
                peak = max(peak, close)
                worst = max(worst, peak - close)
            out.append(Fall(crash.name, worst, worst / capital))
    return out


def gaps(book: judge_book.Book, held: Sequence[int], capital: int, gap_bp: int) -> list[float]:
    """What a gap of `gap_bp` basis points over one night costs the pence held at each close, as a
    share of the whole `capital`, each cost rounded half up to whole pence."""
    if capital < 1 or len(held) != len(book.equity):
        raise ValueError(f"capital {capital}, {len(held)} days held of {len(book.equity)}")
    return [(h * gap_bp + judge_book.FULL // 2) // judge_book.FULL / capital for h in held]
