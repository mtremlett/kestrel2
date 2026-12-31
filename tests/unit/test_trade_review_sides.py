"""A desk trade is closed by its own shares, whatever a test trade holds of the line."""

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

import pytest

from desk import book, running_reviews, trade_review
from desk.broker import Fill
from desk.lines import LINES
from desk.store_parts import Bar

BOUGHT, SOLD = date(2026, 12, 7), date(2026, 12, 8)


@pytest.mark.parametrize(
    ("sold", "unjudged"), [(26, 0), (27, 1)], ids=["own shares", "test share too"]
)
def test_a_desk_trade_sold_while_a_test_share_is_held_is_still_reviewed(
    tmp_path: Path, sold: int, unjudged: int
) -> None:
    bought = f"{BOUGHT:%Y%m%d}-rsi2-IITU"
    row = f"{bought},26,37,1,33,962,104,37"
    (tmp_path / "sizes.csv").write_text(f"header\n{row}\n", encoding="utf-8")
    test_buy = f"{BOUGHT:%Y%m%d}-zoo_rsi-IITU"
    sale = f"{SOLD:%Y%m%d}-rsi2-IITU-sale"
    book._record(
        tmp_path,
        [
            Fill("b.01", bought, "IITU", 26, Decimal(37), BOUGHT),
            Fill("z.01", test_buy, "IITU", 1, Decimal(37), BOUGHT),
            Fill("s.01", sale, "IITU", -sold, Decimal(40), SOLD),
        ],
    )
    week = trade_review.week(tmp_path, SOLD)
    #: a sale of one more takes the test share too: its trade closes, its size never kept
    assert (week.kept, week.broken, week.unjudged) == (1, 0, unjudged), week
    line, p = next(x for x in LINES if x.symbol == "IITU"), Decimal(38)
    bars = [Bar(day, p, p, p, p, 1000) for day in (BOUGHT, SOLD)]
    desk = Mock(root=tmp_path, held=Mock(return_value=({line: bars}, ())))
    post = Mock(return_value=1)
    running_reviews.closed_review(desk, datetime(2026, 12, 8, 21, tzinfo=UTC), post)
    assert post.call_count == 1 + unjudged, "each side's trade is told, none lost as a repeat"
