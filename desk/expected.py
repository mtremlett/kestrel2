"""expected - THE PROFIT THE ENGINE EXPECTED: a paper day lived again at the pretend broker."""

from __future__ import annotations

import shutil
from collections.abc import Mapping, Sequence
from dataclasses import astuple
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
    """THE PROFIT THE ENGINE EXPECTED OF A DAY: the desk's folder copied into a scratch one with
    the ledger and the records cut back to the days before it, its holdings then given to a
    Pretend broker on the same bars, and the day run there by day.run, the one engine (B2).
    The expected profit is that record's: None where its book was not the broker's."""
    with TemporaryDirectory() as scratch:
        copy = Path(scratch) / root.name
        shutil.copytree(root, copy)
        keep(copy / book.LEDGER, [COLUMNS, *(astuple(f) for f in book.fills(root) if f.day < on)])
        kept = [record for record in day.records(root) if record.day < on]
        keep(copy / day.RECORDS, [day.HEADER, *(day._row(record) for record in kept)])
        broker = Pretend(archive, {})
        for symbol, shares in book.positions(copy).items():
            broker.inject(symbol, shares)
        broker.open(on)
        return day.run(copy, archive, broker, settings, on, rates).profit
