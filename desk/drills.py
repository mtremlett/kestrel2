"""drills - THE RESTART AND THE LOST BROKER LINK, rehearsed on a throwaway practice desk at the
pretend broker and dated on the desk's record (RB-1138), for the A-GATE to see both are fresh.
In the first the desk dies once the broker has its buy and finds the link broken as it starts
again; in the second the link drops before the buy arrives. Each is asked again through the
desk's one send. Only a drill that kept every promise gets a line; the record is only added to."""

from __future__ import annotations

from contextlib import suppress
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from desk import book
from desk.broker import Crash, Fault, Pretend
from desk.lines import Line
from desk.orders import Order, Refused, Settings
from desk.store import Bar

DRILLS_KEPT = "drills_kept.csv"  #: beside the desk's records: the day, then the drill's name
DRILLS = (("restart", Fault.RESTART), ("lost broker link", Fault.DISCONNECT))
DRILL_ASKS = 3  #: the desk's next steps after the fault: the link's, the buy's and one more
#: the ways the send path ends a drill early
DIED = (book.Alarm, Refused, Crash, OSError, RuntimeError, ValueError, LookupError)


def rehearse(root: Path, at: datetime) -> list[str]:
    """Both drills tried: each that kept every promise is added to the record under at's day.
    Each broken one is told in words, with no line; none broken gives an empty list."""
    broken = []
    for name, fault in DRILLS:
        try:
            with TemporaryDirectory() as scratch:
                lost = [p for p, kept in _tried(Path(scratch), fault, at).items() if not kept]
        except DIED as died:  #: told as a broken drill; the night goes on
            lost = [f"it died: {type(died).__name__}: {died}"]
        if lost:
            broken.append(f"DRILL BROKEN, {name}: {'; '.join(lost)}.")
            continue
        root.mkdir(parents=True, exist_ok=True)
        with (root / DRILLS_KEPT).open("a", encoding="utf-8") as record:
            record.write(f"{at.date().isoformat()},{name}\n")
    return broken


def _tried(desk: Path, fault: Fault, at: datetime) -> dict[str, bool]:
    """One buy through the fault and asked again; each promise, and whether it was kept."""
    line, today = Line("DRILL", "LSE", "GBP", 1), at.date()
    bar = Bar(today, Decimal(50), Decimal(51), Decimal(49), Decimal(51), 1)
    broker, room = Pretend({line: (bar,)}, {line.symbol: fault}), Settings(Decimal(10_000))
    buy = Order("drill-buy", line, 10, Decimal(50), Decimal(1), Decimal(45), session=today)
    broker.open(today)
    with suppress(Crash):  #: the practice desk dies here
        book.send(desk, broker, buy, room)
    for _ in range(DRILL_ASKS):
        book.send(desk, broker, buy, room)
    held = ((line.symbol, buy.quantity),)
    return {
        "the broker received the buy once": broker.submitted() == (buy.order_id,),
        "the shares held are those ordered": broker.holdings() == held,
        "the desk's book says the same": book.positions(desk) == dict(held),
        "the stop rests for them all": broker.stops() == held,
    }
