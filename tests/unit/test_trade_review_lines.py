"""A closed trade is held against the number of lines the desk may hold at once."""

from datetime import date
from decimal import Decimal
from pathlib import Path

from desk import book, orders, trade_review
from desk.broker import Fill

BEFORE, BOUGHT, SOLD = date(2026, 12, 3), date(2026, 12, 4), date(2026, 12, 7)


def _buy(rule: str, line: str, shares: int = 1) -> Fill:
    order = f"{BEFORE:%Y%m%d}-{rule}-{line}"
    return Fill(f"{line}.{shares}", order, line, shares, Decimal(10), BEFORE)


def _closed(
    root: Path, others: int, rule: str = "rsi2", held_as: str = "rsi2", added: bool = False
) -> trade_review.ReviewLine | None:
    """IITU bought on top of others held lines (one more already sold), sold at a profit."""
    bought = f"{BOUGHT:%Y%m%d}-{rule}-IITU"
    root.mkdir()
    row = f"{bought},26,37,1,33,962,104,37"
    (root / "sizes.csv").write_text(f"header\n{row}\n", encoding="utf-8")
    held = [_buy(held_as, f"L{n}") for n in range(others)]
    gone = [_buy("rsi2", "GONE"), _buy("rsi2", "GONE", -1)]
    first = [_buy("rsi2", "IITU")] if added else []
    buy = Fill("b.01", bought, "IITU", 26, Decimal(37), BOUGHT)
    sale = Fill("s.01", f"{SOLD:%Y%m%d}-{rule}-IITU-sale", "IITU", -26, Decimal(40), SOLD)
    book._record(root, [*held, *gone, *first, buy, sale])
    return trade_review.judged(root, sale, buy)


def test_a_winner_bought_as_a_line_too_many_is_broken_and_one_with_room_is_kept(
    tmp_path: Path,
) -> None:
    full, zoo = orders.HOLDINGS, f"{orders.ZOO}x"
    over = _closed(tmp_path / "over", full)
    assert over is not None and over.broken, over
    assert len(over.causes) == 1 and "lines held limit" in over.causes[0], over
    week = trade_review.week(tmp_path / "over", SOLD)
    assert (week.kept, week.broken) == (0, 1), week
    kept = (
        _closed(tmp_path / "room", full - 1),
        _closed(tmp_path / "test-lines-held", full, held_as=zoo),
        _closed(tmp_path / "test-trade", full, rule=zoo),
        _closed(tmp_path / "added-to-a-held-line", full - 1, added=True),
    )
    assert all(line is not None and not line.broken for line in kept), kept
