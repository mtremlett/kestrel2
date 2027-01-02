"""His release file with a byte mark is read; one that cannot be read holds the buys alone, by name,
and every sale and stop move of the round still goes (RB-1286)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
import test_balanced_first_day as first_day
from test_balanced import FOUR, RATES, ROOM, quiet
from test_balanced_first_day import EVE, FIRST, LINE

from desk import balanced, bar_rounds, book, day, day_parts, halt, rounds, venues
from desk.book_parts import add
from desk.halt import Blocker
from desk.orders import Charges, Order, Settings, stop_under

DAYS = [d for d in venues.sessions("LSE", date(2026, 7, 1), FIRST) if d < FIRST]
FREED = DAYS[-70]  #: his release, over sixty sessions before the round and the pot up since


def _round(root: Path, release: bytes) -> tuple[dict[str, int], dict[str, str]]:
    """London's first round of the month by a book that fell past the limit before his release, the
    file as given, VUAG held a third over its aim: the shares done by line, a sale's under 0, and
    the holding's buys the gate refused, with why."""
    desk, broker = first_day._begun(root, False)
    broker._faults.clear()
    free = Charges(*[Decimal(0)] * 5)
    rows = [
        day.Record(d, Decimal(p), free, Decimal(0), (), Decimal(0), 0)
        for d, p in ((DAYS[-72], -40_000), (FREED, 1_000))
    ]
    assert add(root / day.RECORDS, day.HEADER, map(day_parts._row, rows))
    saved, line = desk.held(FIRST)[0], LINE["VUAG"]
    aims = balanced._aims(root, saved, RATES, (FIRST, EVE), ROOM, {}, every=True)
    assert isinstance(aims, dict), aims
    shares, at = int(aims["VUAG"][0] * Decimal("1.3")), saved[line][-1].close
    name, stop = "20261230-balanced-VUAG", stop_under(line, at)
    order = Order(name, line, shares, at, Decimal(1), stop, session=EVE)
    assert book.send(root, broker, order, Settings(ROOM.capital * 20)).filled == shares
    quiet(root, FIRST)
    (root / day_parts.FALL_RELEASE).write_bytes(release)
    broker.open(FIRST)
    now = datetime(FIRST.year, FIRST.month, FIRST.day, 8, 5, tzinfo=UTC)
    rounds._round(desk, broker, "LSE", now)  # type: ignore[arg-type] # the pretend broker
    assert dict(broker.stops()) == book.positions(root), "each line's stop rests for its shares"
    gate = halt.morning(root, FIRST).get(Blocker.GATE, ())
    refused = {b.order_id.split("-")[2]: b.reason for b in gate if "-balanced-" in b.order_id}
    return {f.symbol: f.quantity for f in book.fills(root) if f.day == FIRST}, refused


def test_a_release_file_with_a_byte_mark_is_read_and_one_unread_holds_the_buys_alone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real, moved = bar_rounds._restop, list[int]()

    def restop(*args: Any, **named: Any) -> Any:
        moved.append(1)
        return real(*args, **named)

    monkeypatch.setattr(bar_rounds, "_restop", restop)
    text = f"{FREED}\r\n"
    plain = _round(tmp_path / "plain", text.encode())
    assert plain[0].pop("VUAG") < 0 < len(plain[0]), f"the sale and a buy go: {plain}"
    went = dict[str, object]()
    for what, release in (
        ("marked", b"\xef\xbb\xbf" + text.encode()),
        ("sixteen", b"\xff\xfe" + text.encode("utf-16-le")),
        ("words", b"yes, go on\n"),
    ):
        moved.clear()
        try:
            done, refused = _round(tmp_path / what, release)
        except ValueError as broke:  #: the round stopped part way
            went[what] = f"the round broke: {broke}"
            continue
        assert done.pop("VUAG") < 0, f"{what}: the re-set's sale was held: {done}"
        assert moved, f"{what}: the round never reached its stop moves"
        went[what] = "as the plain one" if (done, refused) == plain else (done, refused)
        if what != "marked":
            assert not done, f"{what}: bought on a release that cannot be read: {done}"
            assert set(refused) >= {*FOUR} - {"VUAG"}, refused
            assert all(day_parts.FALL_RELEASE in why for why in refused.values()), refused
            went[what] = "the buys alone are held"
    held = "the buys alone are held"
    assert went == {"marked": "as the plain one", "sixteen": held, "words": held}
