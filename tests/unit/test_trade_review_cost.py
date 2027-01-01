"""A closed trade's buy is set against the cost model: a dearer fill is broken for cost."""

from datetime import date
from decimal import Decimal
from pathlib import Path

from desk import book, trade_review
from desk.broker import Fill

DECIDED, BOUGHT, SOLD = date(2026, 12, 3), date(2026, 12, 4), date(2026, 12, 7)


def _closed(root: Path, filled: str, counted: str = ",37") -> trade_review.ReviewLine | None:
    """26 IITU sized at 37, bought at filled and sold at a profit, judged off the ledger."""
    bought = f"{DECIDED:%Y%m%d}-rsi2-IITU"
    root.mkdir()
    row = f"{bought},26,37,1,33,962,104{counted}"
    (root / "sizes.csv").write_text(f"header\n{row}\n", encoding="utf-8")
    buy = Fill("b.01", bought, "IITU", 26, Decimal(filled), BOUGHT)
    sale = Fill("s.01", f"{BOUGHT:%Y%m%d}-rsi2-IITU-sale", "IITU", -26, Decimal(40), SOLD)
    book._record(root, [buy, sale])
    return trade_review.judged(root, sale, buy)


def test_a_winner_bought_dearer_than_the_model_is_broken_for_cost_and_one_inside_it_is_kept(
    tmp_path: Path,
) -> None:
    dear = _closed(tmp_path / "dear", "37.90")
    assert dear is not None and dear.causes == ("cost over model",), dear
    week = trade_review.week(tmp_path / "dear", SOLD)
    assert (week.kept, week.broken, week.first_cause) == (0, 1, "cost over model"), week
    fair = _closed(tmp_path / "fair", "37")
    assert fair is not None and not fair.broken and fair.buy_cost_checked, fair
    old = _closed(tmp_path / "old", "37.90", "")  # a row with no price it was sized at
    assert old is not None and not old.broken and not old.buy_cost_checked, old
