"""The London funds that pay, with their dividends in: each answer of the archive kept only
where its moves agree with the broker's own prices."""

from __future__ import annotations

import itertools
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

from desk import archive, bars, store
from desk.bars_read import BROKERS_ONLY
from desk.lines import TAG, Line
from desk.store import Bar


def plain_of(twin: Line) -> tuple[str, str]:
    """The line a copy with dividends in is of: its symbol and venue."""
    return twin.symbol.removesuffix(TAG), twin.venue


def paying(listed: Iterable[Line]) -> tuple[Line, ...]:
    """Each London fund that pays, again with dividends in; of two listings the later is taken."""
    pays = ("ISF", "VUSA", "EQQQ", "IDTL", "IGLT", "ERNS")
    held = {ln.symbol: ln for ln in listed if ln.venue == "LSE" and ln.symbol in pays}
    return tuple(replace(ln, symbol=ln.symbol + TAG, adjusted=True) for ln in held.values())


#: A day's move may differ from the broker's by this much (rounding); a dividend adds up to a tenth.
AGREE, DIVIDEND = Decimal("0.001"), Decimal("1.1")


def _false_falls(answer: Sequence[Bar], broker: Sequence[Bar]) -> list[tuple[date, Decimal]]:
    """The days the answer moves otherwise than the broker's price: a fall the broker never had,
    or a rise more than a dividend explains, between two days both hold.
    Beside each, how far its move stood from the broker's, in parts of a hundred."""
    mine = {bar.day: bar.close for bar in broker}
    both = [(bar.day, bar.close, mine[bar.day]) for bar in answer if bar.day in mine]
    fault = []
    for (_, was, base), (day, now, price) in itertools.pairwise(both):
        moved = (now / was) / (price / base)
        if not 1 - AGREE <= moved <= DIVIDEND:
            fault.append((day, (moved - 1) * 100))
    return fault


def kept(
    root: Path,
    answers: Mapping[Line, tuple[Bar, ...] | store.Refused],
    bad: set[tuple[str, str]],
) -> str:
    """Keep each London answer under its twin's name only when, on the days the desk holds the
    broker's own price, its moves match the broker's but for a rise a dividend explains. A false
    move is named by day and size, and no broker price to check on is said: in either, nothing of
    the answer is kept. `bad`: filled with the plain line of each not kept."""
    said = ""
    for line, answer in answers.items():
        unkept = True
        if isinstance(answer, store.Refused):
            said += f"; with dividends refused: {line.symbol} ({answer.reason})"
            bad.add(plain_of(line))
            continue
        plain = replace(line, symbol=line.symbol.removesuffix(TAG), adjusted=False)
        try:
            broker = bars.daily(root / bars.LIVE, plain, BROKERS_ONLY)
        except (LookupError, FileNotFoundError):
            broker = ()
        false = _false_falls(answer, broker)
        if len({b.day for b in answer} & {b.day for b in broker}) < 2:
            said += f"; {line.symbol} not kept: no broker price of {plain.symbol} to check it on"
        elif false:
            said += f"; {line.symbol} not kept: moves the broker's price never had on "
            said += ", ".join(f"{day} ({size:+.2f} in 100)" for day, size in false)
        else:
            archive.keep_reference(root / bars.LIVE, line, answer)
            unkept = False
        if unkept:
            bad.add(plain_of(line))
    return said
