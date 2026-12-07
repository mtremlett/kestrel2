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

from desk import book, day, halt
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
    settings and rates. Refused, named, a day the engine alone cannot live as it was: one that
    opens holding lines (the desk keeps each buy's stop undated, book.levels, so the stop resting
    at that open is not known), or one with a halt or the kill switch on at any moment of it."""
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
    """What of the day the scratch folder would not carry: a halt or the kill switch on in it."""
    if halts := halt.on(root, on):
        return f"a halt in force, called {[h.at.isoformat() for h in halts]}"
    turns = [(at, to) for at, to, _ in book.switch(root) if at.date() <= on]
    before = [to for at, to in turns if at.date() < on][-1:]
    if book.Switch.ON in before + [to for at, to in turns if at.date() == on]:
        return "the kill switch on"
    return ""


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
