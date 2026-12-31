"""Each fill falls on its own side of the book: a share the zoo buys of a line the desk holds never
enters the desk's own day, and its record stays, on the zoo's side."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from desk import book, book_fills, book_parts2, day_parts, day_zoo, intraday, orders
from desk.broker import Pretend
from desk.lines import Line
from desk.orders import Order, Settings
from desk.store import Bar

MON, TUE, WED = (date(2025, 11, n) for n in (10, 11, 12))
LINE = Line("A", "LSE", "GBP", 1)
#: each day's open and close: the zoo's share, bought on Tuesday's open, loses ten pounds that day
BARS = tuple(
    Bar(on, Decimal(opened), Decimal(opened), Decimal(shut), Decimal(shut), 10**7)
    for on, opened, shut in ((MON, 50, 50), (TUE, 100, 90), (WED, 80, 80))
)
RATES = {"GBP": Decimal(1)}
Parts = tuple[Decimal | None, Decimal | None]


class _Rule:
    """In the market while it has seen one bar, out from the second: it buys, then sells."""

    def __init__(self) -> None:
        self.seen = 0

    def step(self, bar: Bar, holding: bool) -> bool:  # noqa: ARG002  # a double: it counts bars
        self.seen += 1
        return self.seen < 2


def _lived(root: Path, zoo: bool) -> tuple[list[Parts], list[Parts], int]:
    """The desk buys ten of A on Monday and holds them; with the zoo on, its round buys one share
    on Tuesday and sells it on Wednesday. Each side's profit and worth at both days' ends, and the
    fills the ledger keeps."""
    root.mkdir()
    broker, sent = Pretend({LINE: BARS}, {}), list[book.Sent]()
    for bar in BARS:
        book.record_rates(root, bar.day, RATES)
    broker.open(MON)
    buy = Order("20251110-desk-A", LINE, 10, *map(Decimal, (50, 1, 45)))
    assert book.send(root, broker, buy, Settings(Decimal(10_000))).filled == 10
    desks, zoos = list[Parts](), list[Parts]()
    for n, on in ((1, TUE), (2, WED)):
        broker.open(on)
        if zoo:
            due, seen = {"A": LINE}, {LINE: BARS[:n]}
            day_zoo._zoo(root, broker, on, None, due, seen, RATES, sent)
        for side, parts in ((book.Side.DESK, desks), (book.Side.ZOO, zoos)):
            parts.append(day_parts.side_profit(root, {LINE: BARS}, on, (), side))
    assert [s.filled for s in sent] == [1, 1] * zoo, "the zoo did not buy and sell its share"
    return desks, zoos, len(book.fills(root))


def test_a_zoo_share_of_the_desks_line_never_enters_the_desks_own_day(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The desk's day is the same to the penny with the zoo's share beside its ten and without it;
    the zoo's loss is on the zoo's own side, and its fills stay in the ledger."""
    monkeypatch.setattr(intraday, "ZOO_DAILY", {"zoo_one": _Rule})
    monkeypatch.setattr(intraday, "zoo_lines", lambda: (LINE,))
    monkeypatch.setattr(day_zoo, "POLLED_LINES", (LINE,))
    alone, none, bought = _lived(tmp_path / "alone", zoo=False)
    desks, zoos, kept = _lived(tmp_path / "beside", zoo=True)
    assert (bought, kept) == (1, 3), "the zoo's fills have lost their record"
    assert desks == alone, "the zoo's share is in the desk's own day"
    assert [worth for _, worth in none] == [0, 0] and [worth for _, worth in zoos] == [90, 0]
    assert all(made is not None and made <= -10 for made, _ in zoos), "the zoo's loss is lost"


def test_one_sale_of_two_sides_shares_is_each_sides_own_part(tmp_path: Path) -> None:
    """A stranger's four adopted onto the line the zoo opened are the zoo's; go flat then sells
    the desk's ten and the zoo's five: each side has its own part, and a rate owed withholds
    both."""
    broker = Pretend({LINE: BARS}, {})
    broker.open(MON)
    room = Settings(Decimal(10_000))
    zoos = Order("20251110-zoo_x-A-0800B", LINE, 1, *map(Decimal, (50, 1, 45)))
    book.send(tmp_path, broker, zoos, room)
    buy = Order("20251110-desk-A", LINE, 10, *map(Decimal, (50, 1, 45)))
    book.send(tmp_path, broker, buy, room)
    broker.inject("A", 4)
    book_parts2.adopt(tmp_path, LINE, 4, Decimal(50), MON)
    apart = [book_fills.shares_of(tmp_path, side)["A"] for side in book.Side]
    assert apart == [10, 5, 0], "the sides do not add up to the fifteen, each its own"
    book.send(tmp_path, broker, orders.Sale("20251110-goflat-A", LINE, 15), room)
    sold = [side for f, side in book.holders(tmp_path) if f.quantity < 0]
    assert sold == [book.Side.DESK, book.Side.ZOO]
    owed = day_parts.rate_owed(tmp_path, {LINE: BARS}, MON, date.min, 0)
    assert len(owed) == 5 and set(owed.values()) == {book.Side.DESK, book.Side.ZOO}
