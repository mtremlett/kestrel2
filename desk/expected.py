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
from desk.orders import Settings, is_zoo
from desk.store import Bar


def lived(
    root: Path,
    archive: Mapping[Line, Sequence[Bar]],
    settings: Settings,
    on: date,
    rates: Mapping[str, Decimal],
) -> day.Record:
    """The record the engine expected of the day `on`, the real folder `root` only read: a scratch
    folder is given the ledger's fills, stop levels, records and rates from before the day; the
    pretend broker holds what that ledger holds, each line under the stop its newest buy rested;
    then the day is run whole (day.run) on the same bars, settings and rates."""
    with TemporaryDirectory() as scratch:
        again = Path(scratch) / root.name
        broker = Pretend(archive, {})
        _before(root, again, on, broker)
        broker.open(on)
        return day.run(again, archive, broker, settings, on, rates)


def _before(root: Path, lived: Path, on: date, broker: Pretend) -> None:
    """The ledger as it stood when the day opened, in `lived` and at the broker."""
    fills = [fill for fill in book.fills(root) if fill.day < on]
    #: the real broker's ids kept apart from the ones the pretend broker gives from X00001
    book._record(lived, [replace(fill, execution_id=f"real-{fill.execution_id}") for fill in fills])
    kept = book.levels(root)
    levels = {f"{f.order_id}-stop": f for f in fills if f.quantity > 0}
    keep(lived / book.STOPS, [book.LEVELS, *((k, v) for k, v in kept.items() if k in levels)])
    rows = [day._row(record) for record in day.records(root) if record.day < on]
    keep(lived / day.RECORDS, [day.HEADER, *rows])
    for (rated, currency), rate in sorted(book.rates_kept(root).items()):
        if rated < on:
            book.record_rates(lived, rated, {currency: rate})
    newest = {levels[k].symbol: k for k in levels if k in kept}  #: fills in the order made
    for symbol, shares in book.positions(lived).items():
        broker.inject(symbol, shares)
        if shares > 0 and symbol in newest:
            broker.put_stop_back(symbol, kept[newest[symbol]], is_zoo(newest[symbol]))
