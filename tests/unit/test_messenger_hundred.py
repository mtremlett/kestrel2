"""Part of RB-949: the evening message says how far the day fell from 100 and 1,000 pounds."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

from test_messenger import MON, NINE, READY, _posts

from desk import book, day, messenger
from desk.orders import Charges

NIL = Decimal(0)


def _evening(root: Path, profit: str, costs: str, market: str) -> str:
    """The evening message over one record of today: its profit, costs and the market's move."""
    paid, free = Charges(Decimal(costs), *[NIL] * 4), Charges(*[NIL] * 5)
    earlier = day.Record(date(2026, 11, 13), NIL, free, NIL, (), NIL, 0, (), 0)
    kept = day.Record(MON.date(), Decimal(profit), paid, Decimal(market), (), NIL, 0, (), 0)
    book._write(root / day.RECORDS, [day.HEADER, *map(day._row, [earlier, kept])])
    told = messenger.evening(root, NINE, READY, _posts())
    assert told is not None
    return told.text


def test_a_day_under_100_says_how_far_and_its_largest_cause(tmp_path: Path) -> None:
    costly = _evening(tmp_path / "costly", "40", "25", "-10")
    assert "£60.00 short of £100 a day; £960.00 short of £1,000" in costly
    assert "Largest cause: the trades made £65.00 before costs" in costly
    fallen = _evening(tmp_path / "fallen", "30", "5", "-50")
    assert "£70.00 short of £100 a day; £970.00 short of £1,000" in fallen
    assert "Largest cause: the trades made £35.00 before costs" in fallen
    good = _evening(tmp_path / "good", "120", "5", "-50")
    assert "£20.00 over £100 a day; £880.00 short of £1,000" in good
    assert "Largest cause" not in good
