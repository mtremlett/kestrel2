"""A closed trade's buy is set against the cost model: a dearer fill is broken for cost."""

from datetime import date
from decimal import Decimal
from pathlib import Path

from desk import book, trade_review
from desk.broker import Fill

DECIDED, BOUGHT, SOLD = date(2026, 12, 3), date(2026, 12, 4), date(2026, 12, 7)


def _opened(_symbol: str, _day: date) -> Decimal:
    """The open each buy was due at: its rule buys at the next open."""
    return Decimal(37)


def _closed(root: Path, filled: str, counted: str = ",37") -> trade_review.ReviewLine | None:
    """26 IITU due at an open of 37, bought at filled, sold at a profit, judged off the ledger."""
    bought = f"{DECIDED:%Y%m%d}-rsi2-IITU"
    root.mkdir()
    row = f"{bought},26,37,1,33,962,104{counted}"
    (root / "sizes.csv").write_text(f"header\n{row}\n", encoding="utf-8")
    buy = Fill("b.01", bought, "IITU", 26, Decimal(filled), BOUGHT)
    sale = Fill("s.01", f"{BOUGHT:%Y%m%d}-rsi2-IITU-sale", "IITU", -26, Decimal(40), SOLD)
    book._record(root, [buy, sale])
    return trade_review.judged(root, sale, buy, _opened)


def test_a_winner_bought_dearer_than_the_model_is_broken_for_cost_and_one_inside_it_is_kept(
    tmp_path: Path,
) -> None:
    dear = _closed(tmp_path / "dear", "37.90")
    assert dear is not None and dear.causes == ("cost over model",), dear
    week = trade_review.week(tmp_path / "dear", SOLD, _opened)
    assert (week.kept, week.broken, week.first_cause) == (0, 1, "cost over model"), week
    fair = _closed(tmp_path / "fair", "37")
    assert fair is not None and not fair.broken and fair.buy_cost_checked, fair
    cheap = _closed(tmp_path / "cheap", "36.50")
    assert cheap and not cheap.broken and "gained 1.35% on 37" in cheap.nights[0], cheap
    old = _closed(tmp_path / "old", "37.90", "")  # no price it was sized at: the open still judges
    assert old is not None and old.broken and old.buy_cost_checked, old
    assert "price at sending not known" in old.nights[0], old
    buy, sale = book.fills(tmp_path / "dear")
    blind = trade_review.judged(tmp_path / "dear", sale, buy)
    assert blind and not blind.broken and not blind.buy_cost_checked, blind  #: no open held
