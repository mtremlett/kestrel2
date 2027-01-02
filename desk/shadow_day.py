"""shadow_day - THE SHADOW DESK LIVES A DAY ON ITS OWN BOOK (RB-892, his words of 22 Dec). Its
records are in a folder of their own, beside nothing of the paper desk's; its door is the
shadow's, so it never dials a broker. It does the desk's day that needs no broker (the kill
switch's drill, on the day's own book), asks the account once through its door, and keeps the
refusal as the day's record: what it could not do is named, never passed as done."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, date, datetime, time
from pathlib import Path

from desk import paper
from desk.running import _drill
from desk.running_notes import _note
from desk.shadow_broker import Price, Rate, Shadow

FOLDER, BOOK = "shadow", "book"  #: the shadow's folder under a root, and its book within it
SHADOW_NOTE = "shadow day: the account was not read, the shadow's door never dials: {}"
SHADOW_BEGINS = time(7, 15)  #: the moment of the day the shadow desk begins


def live(root: Path, on: date) -> Path:
    """The shadow desk's day `on`, kept in its own folder under `root`, which is given back:
    the book there has the day's drill of the kill switch and the account's refusal."""
    folder = root / FOLDER
    book = folder / BOOK
    book.mkdir(parents=True, exist_ok=True)
    now = datetime.combine(on, SHADOW_BEGINS, UTC)
    _drill(book, now)
    try:
        paper.read(paper.Door(paper.DESK, shadow=True))
    except paper.Shadowed as refused:
        _note(book, now, "shadow", SHADOW_NOTE.format(refused))
    else:
        raise RuntimeError("the shadow desk's door read the paper account: it must never")
    return folder


def broker(root: Path, price: Price, rate: Rate, clock: Callable[[], datetime]) -> Shadow:
    """The shadow desk's own pretend broker, its record in the shadow's folder under `root`."""
    return Shadow(root / FOLDER, price, rate, clock)
