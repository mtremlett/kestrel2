"""A closed trade is held against the number of lines the desk may hold at once."""

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from desk import book, orders, trade_review
from desk.broker import Fill

BOUGHT, SOLD = date(2026, 12, 4), date(2026, 12, 7)


def _closed(root: Path, others: int, bought: date = BOUGHT) -> trade_review.ReviewLine | None:
    """IITU bought on top of others held lines (one more already sold, and one a test trade's),
    sold at a profit."""
    name, before = f"{bought:%Y%m%d}-rsi2-IITU", bought - timedelta(days=1)
    root.mkdir()
    row = f"{name},26,37,1,33,962,104,37"
    (root / "sizes.csv").write_text(f"header\n{row}\n", encoding="utf-8")
    held = [
        Fill(f"h{n}.01", f"{before:%Y%m%d}-rsi2-L{n}", f"L{n}", 1, Decimal(10), before)
        for n in range(others)
    ]
    apart = [
        Fill("g1.01", f"{before:%Y%m%d}-rsi2-GONE", "GONE", 1, Decimal(10), before),
        Fill("g2.01", f"{before:%Y%m%d}-rsi2-GONE-sale", "GONE", -1, Decimal(10), before),
        Fill("z1.01", f"{before:%Y%m%d}-zoo_rsi-ZOO", "ZOO", 1, Decimal(10), before),
    ]
    sold = bought + (SOLD - BOUGHT)
    buy = Fill("b.01", name, "IITU", 26, Decimal(37), bought)
    sale = Fill("s.01", f"{sold:%Y%m%d}-rsi2-IITU-sale", "IITU", -26, Decimal(40), sold)
    book._record(root, [*held, *apart, buy, sale])
    return trade_review.judged(root, sale, buy)


def test_a_winner_bought_as_a_line_too_many_is_broken_and_one_with_room_is_kept(
    tmp_path: Path,
) -> None:
    full = orders.HOLDINGS
    over = _closed(tmp_path / "over", full)
    assert over is not None and over.broken, over
    assert len(over.causes) == 1 and "lines held limit" in over.causes[0], over
    week = trade_review.week(tmp_path / "over", SOLD)
    assert (week.kept, week.broken) == (0, 1), week
    room = _closed(tmp_path / "room", full - 1)
    assert room is not None and not room.broken, room
    #: from his 27 Dec ruling the desk may hold twenty on paper: the twentieth kept, one more not
    for others, broken in ((19, False), (20, True)):
        late = _closed(tmp_path / str(others), others, trade_review.TWENTY_FROM)
        assert late is not None and late.broken is broken, late
