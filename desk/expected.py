"""expected - EACH PAPER DAY LIVED AGAIN AT THE PRETEND BROKER (Q1): the day's bars and the ledger's
holdings before it, run through the desk's own day against the pretend broker in a scratch folder,
give the record the engine expected. Set beside the day's real record, the gap is what the paper
broker's fills did that the engine did not: the slip, a stop met elsewhere, a fill missed."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from desk import book, day
from desk.book_parts import keep
from desk.broker import Pretend
from desk.lines import Line
from desk.orders import Settings
from desk.store import Bar


def lived(
    root: Path,
    archive: Mapping[Line, Sequence[Bar]],
    settings: Settings,
    on: date,
    rates: Mapping[str, Decimal],
) -> day.Record:
    """The record the engine expected of the day `on`, the real folder `root` only read: a scratch
    folder is given the ledger's fills, records and rates from before the day, and the day is run
    whole (day.run) at the pretend broker on the same bars, settings and rates. A day that opens
    holding lines is refused, named: the desk keeps each buy's stop undated (book.levels, a
    history that moves), so the stop resting at that day's open is not known, and a day lived
    under a later stop, or none, would be a guess."""
    with TemporaryDirectory() as scratch:
        again = Path(scratch) / root.name
        _before(root, again, on)
        if held := sorted(book.positions(again)):
            words = f"{on}: opens holding {held}, whose stops as they rested then are not kept"
            raise NotImplementedError(words)
        broker = Pretend(archive, {})
        broker.open(on)
        return day.run(again, archive, broker, settings, on, rates)


def _before(root: Path, lived: Path, on: date) -> None:
    """The ledger, records and rates as they stood when the day opened, in `lived`."""
    fills = [fill for fill in book.fills(root) if fill.day < on]
    #: the real broker's ids kept apart from the ones the pretend broker gives from X00001
    book._record(lived, [replace(fill, execution_id=f"real-{fill.execution_id}") for fill in fills])
    rows = [day._row(record) for record in day.records(root) if record.day < on]
    keep(lived / day.RECORDS, [day.HEADER, *rows])
    for (rated, currency), rate in sorted(book.rates_kept(root).items()):
        if rated < on:
            book.record_rates(lived, rated, {currency: rate})
