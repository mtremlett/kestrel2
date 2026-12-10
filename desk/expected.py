"""expected - THE PROFIT THE ENGINE EXPECTED: a paper day lived again at the pretend broker."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import astuple, replace
from datetime import date
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from desk import book, day
from desk.book_parts import keep
from desk.book_parts2 import COLUMNS
from desk.broker import Pretend
from desk.lines import Line
from desk.orders import Settings
from desk.store import Bar


def expected(
    root: Path,
    archive: Mapping[Line, Sequence[Bar]],
    settings: Settings,
    on: date,
    rates: Mapping[str, Decimal],
) -> Decimal | None:
    """THE PROFIT THE ENGINE EXPECTED OF A DAY: a scratch folder holding only the desk's
    ledger and records of the days before it (no halt, stop or note from after it can reach the
    day), its holdings then given, each under its buy's stop, to a Pretend broker on the same
    bars, and the day run there by day.run, the one engine (B2).
    The expected profit is that record's: None where its book was not the broker's."""
    with TemporaryDirectory() as scratch:
        copy = Path(scratch) / root.name
        copy.mkdir()
        past = [f for f in book.fills(root) if f.day < on]
        #: the past under ids of its own: the pretend numbers its fills from X00001 again
        old = [replace(f, execution_id=f"past-{f.execution_id}") for f in past]
        keep(copy / book.LEDGER, [COLUMNS, *(astuple(f) for f in old)])
        rested = {f"{f.order_id}-stop" for f in past if f.quantity > 0}
        kept_stops = [(n, level) for n, level in book.levels(root).items() if n in rested]
        keep(copy / book.STOPS, [book.LEVELS, *kept_stops])
        kept = [record for record in day.records(root) if record.day < on]
        keep(copy / day.RECORDS, [day.HEADER, *(day._row(record) for record in kept)])
        broker = Pretend(archive, {})
        for symbol, shares in book.positions(copy).items():
            broker.inject(symbol, shares)
            buy = next(f for f in reversed(past) if f.symbol == symbol and f.quantity > 0)
            broker.put_stop_back(symbol, book.levels(copy)[f"{buy.order_id}-stop"])
        broker.open(on)
        return day.run(copy, archive, broker, settings, on, rates).profit
