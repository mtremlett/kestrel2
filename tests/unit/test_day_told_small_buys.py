"""The weekly line names the buys too small to cover their own costs (G4)."""

from datetime import date
from decimal import Decimal
from pathlib import Path

from desk import book, day_told
from desk.broker import Pretend
from desk.lines import Line
from desk.orders import Leg, Order, Settings, charges, pennies
from desk.store import Bar

SMALL, LARGE, OLD = (Line(s, "LSE", "GBP", 1) for s in ("SMA", "LAR", "OLD"))
BEFORE, WEEK, MONDAY = date(2025, 1, 31), date(2025, 2, 3), date(2025, 2, 10)
PRICE, RATE = Decimal(10), Decimal(1)


def _week(root: Path, *orders: tuple[date, Order]) -> str:
    """What the first Monday round is told of the week its buys were made in."""
    bar = (PRICE, Decimal("10.2"), Decimal("9.9"), PRICE, 10**7)
    bars = tuple(Bar(d, *bar) for d in (BEFORE, WEEK, date(2025, 2, 7)))
    archive, told = dict.fromkeys((SMALL, LARGE, OLD), bars), list[str]()
    broker = Pretend(archive, {})
    for day in (BEFORE, WEEK):
        broker.open(day)
        for on, order in orders:
            if on == day:
                sent = book.send(root, broker, order, Settings(Decimal(234_000)))
                assert sent.filled == order.quantity, sent
    day_told._blocked_week(root, archive, MONDAY, lambda _name, words: told.append(words))
    return " ".join(told)


def test_the_weekly_line_names_each_buy_whose_costs_in_and_out_pass_what_it_risked(
    tmp_path: Path,
) -> None:
    small = Order("20250131-zoo_small-SMA", SMALL, 1, PRICE, RATE, Decimal("9.50"))
    large = Order("20250131-rsi2-LAR", LARGE, 2000, PRICE, RATE, Decimal("9.00"))
    old = Order("20250130-zoo_small-OLD", OLD, 1, PRICE, RATE, Decimal("9.50"))
    words = _week(tmp_path, (BEFORE, old), (WEEK, small), (WEEK, large))
    trip = (charges(SMALL, leg, 1, PRICE, RATE) for leg in (Leg.BUY, Leg.SALE))
    costs = pennies(sum((c.total for c in trip), Decimal(0)))
    assert costs > Decimal("0.50"), "the planted buy is not too small"
    assert "1 of 2 buys" in words, f"the week's small buy is told to no one: {words!r}"
    assert f"SMA cost £{costs} to risk £0.50" in words, words
    assert "LAR" not in words and "OLD" not in words, words
    (tmp_path / "sound").mkdir()
    assert "too small" not in _week(tmp_path / "sound", (WEEK, large)), "a sound week is told one"
    told = list[str]()
    day_told._blocked_week(tmp_path, {LARGE: ()}, MONDAY, lambda _name, w: told.append(w))
    assert "Not judged for size, no line: SMA." in told[0], told
