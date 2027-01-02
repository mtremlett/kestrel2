"""day: a stranger's dollar shares sold on a day with no dollar rate kept never end the round."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

from desk import book, day, halt
from desk.broker import Pretend
from desk.lines import Line
from desk.orders import Settings
from desk.store import Bar
from desk.venues import sessions

DAYS = sessions("LSE", date(2025, 9, 1), date(2025, 9, 30))
DOLLAR, POUND = Line("A", "LSE", "USD", 1), Line("H", "LSE", "GBP", 1)
ARCHIVE = {
    line: tuple(Bar(d, Decimal(50), Decimal(51), Decimal(49), Decimal(50), 10**7) for d in DAYS)
    for line in (DOLLAR, POUND)
}
NO_DOLLAR = {"GBP": Decimal(1)}
BOTH = {**NO_DOLLAR, "USD": Decimal("0.8")}


def _round(
    root: Path, broker: Pretend, on: date, rates: dict[str, Decimal], told: list[tuple[str, str]]
) -> dict[str, int]:
    before = {line: tuple(b for b in bars if b.day < on) for line, bars in ARCHIVE.items()}
    room = Settings(Decimal(10_000))
    sent = day.trade(
        root, before, broker, room, on, rates, lambda n, w: told.append((n, w)), strangers=True
    )
    return {s.order_id: s.filled for s in sent if "-stranger-" in s.order_id}


def test_a_strangers_dollar_sale_with_no_dollar_rate_kept_never_ends_the_round(
    tmp_path: Path,
) -> None:
    on, after = DAYS[5], DAYS[6]
    root, broker, told = tmp_path, Pretend(ARCHIVE, {}), list[tuple[str, str]]()
    broker.open(on)
    broker.inject("A", 5)
    broker.inject("H", 3)
    sold = _round(root, broker, on, NO_DOLLAR, told)
    assert sold == {f"{on:%Y%m%d}-stranger-A": 5, f"{on:%Y%m%d}-stranger-H": 3}
    _round(root, broker, on, NO_DOLLAR, told)
    broker.open(after)
    _round(root, broker, after, BOTH, told)
    assert not {"A", "H"} & book.positions(root).keys(), "sold at the broker, held in the book"
    assert not halt.on(root, after), "a plain sale is no stop's: it halts nothing"
