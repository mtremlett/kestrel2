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
    whole (day.run) at the pretend broker on the bars up to its end, never later, and the same
    settings and rates. Refused, named, a day the engine alone cannot live as it was: one whose
    real record does not count (a halt in it, an order stopped by one or the kill switch, nothing
    sent) or is not kept, one with a fill on a side the day does not run (the zoo's, an
    incubating rule's), and one that opens holding lines (the desk keeps each buy's stop undated,
    book.levels, so the stop resting at that open is not known)."""
    if why := _unlived(root, on):
        raise NotImplementedError(f"{on}: {why}")
    known = {line: tuple(bar for bar in bars if bar.day <= on) for line, bars in archive.items()}
    with TemporaryDirectory() as scratch:
        again = Path(scratch) / root.name
        _before(root, again, on)
        if held := sorted(book.positions(again)):
            raise NotImplementedError(f"{on}: opens holding {held}, its stops then not kept")
        broker = Pretend(known, {})
        broker.open(on)
        return day.run(again, known, broker, settings, on, rates)


def _unlived(root: Path, on: date) -> str:
    """Why the real day was other than the desk's own day run whole, by its record's verdict
    (Record.counts) and the sides of its fills; empty when it was that day."""
    kept = [record for record in day.records(root) if record.day == on][-1:]
    if not kept or not kept[0].counts:
        return "its record does not count" if kept else "no record of it"
    sides = sorted({book.kind(f.order_id) for f in book.fills(root) if f.day == on} - {"desk"})
    return f"fills on the {sides} side, which the day does not run" if sides else ""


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
