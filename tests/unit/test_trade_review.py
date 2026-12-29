"""The review line of a closed paper trade, judged against its own rule."""

from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

from desk import book, book_parts2, trade_review
from desk.broker import Fill
from desk.lines import LINES
from desk.orders import Order
from desk.trade_review import (
    ClosedTrade,
    ReviewLine,
    WeekCounts,
    review,
    told,
    week_counts,
    week_told,
)

KEPT = ClosedTrade(
    symbol="VUAG",
    ruled_entry=date(2026, 12, 1),
    entered=date(2026, 12, 1),
    ruled_exit=date(2026, 12, 10),
    exited=date(2026, 12, 10),
    ruled_shares=10,
    shares=10,
    cost=Decimal("3.00"),
    modelled_cost=Decimal("3.00"),
    profit=Decimal("-20"),
    risked=Decimal("100"),
    risk_limit=Decimal("100"),
)


def test_a_winner_over_its_risk_limit_is_reviewed_broken() -> None:
    won = replace(KEPT, profit=Decimal("50"))
    over = review(replace(won, risked=Decimal("200")))
    assert over.broken and over.causes == ("over its risk limit",)
    assert not review(won).broken
    assert not review(replace(won, risked=Decimal("99.99"))).broken


def test_a_winner_that_broke_its_rule_is_reviewed_broken() -> None:
    late = replace(KEPT, entered=date(2026, 12, 2), profit=Decimal("50"))
    late_line, kept_line = review(late), review(KEPT)
    assert late_line.broken and late_line.causes[0] == "entered late"
    assert not kept_line.broken and kept_line.causes == ()


def test_each_rule_is_judged_both_ways_and_the_causes_come_in_order() -> None:
    early = review(replace(KEPT, entered=date(2026, 11, 30)))
    assert early.causes == ("entered early",)
    worst = replace(
        KEPT,
        exited=date(2026, 12, 11),
        shares=11,
        cost=Decimal("3.01"),
    )
    assert review(worst).causes == ("left late", "wrong size", "cost over model")
    sooner = replace(KEPT, exited=date(2026, 12, 9), cost=Decimal("2.00"))
    assert review(sooner).causes == ("left early",)


def test_a_winner_past_a_limit_is_broken_and_names_it() -> None:
    past = replace(KEPT, shares=11, profit=Decimal("90"), limits_broken=("loss", "position"))
    line = review(past)
    assert line.broken
    assert line.causes == ("wrong size", "past the loss limit", "past the position limit")
    only = review(replace(KEPT, profit=Decimal("90"), limits_broken=("loss",)))
    assert only.broken and only.causes == ("past the loss limit",)
    assert review(KEPT).causes == ()


def test_a_winner_entered_late_is_marked_broken_and_a_kept_trade_kept() -> None:
    late = review(replace(KEPT, entered=date(2026, 12, 2), profit=Decimal("42")))
    assert late.broken and late.causes == ("entered late",)
    assert not review(KEPT).broken


def test_a_weeks_reviews_are_counted_kept_broken_and_the_commonest_first_cause() -> None:
    lines = (
        ReviewLine("VUAG", False, ()),
        ReviewLine("VUAG", True, ("entered late", "wrong size")),
        ReviewLine("IDTL", True, ("entered late",)),
        ReviewLine("AAPL", True, ("cost over model",)),
    )
    counts = week_counts(lines)
    assert (counts.kept, counts.broken, counts.first_cause) == (1, 3, "entered late")
    quiet = week_counts((ReviewLine("VUAG", False, ()),))
    assert (quiet.kept, quiet.broken, quiet.first_cause) == (1, 0, None)
    assert week_counts(()).first_cause is None


def test_a_review_is_told_as_one_plain_line_kept_or_broken_with_its_causes() -> None:
    assert told(review(KEPT)) == "VUAG: rules kept"
    late = replace(KEPT, symbol="AAPL", entered=date(2026, 12, 2), shares=11, profit=Decimal("5"))
    assert told(review(late)) == "AAPL: broken - entered late, wrong size"


def test_a_weeks_counts_are_told_as_one_plain_sentence() -> None:
    told_week = week_told(WeekCounts(3, 1, "entered late"))
    assert "\n" not in told_week
    assert "3 kept" in told_week and "1 broke" in told_week and "entered late" in told_week
    assert "no closed trade" in week_told(WeekCounts(0, 0, None)).lower()
    assert "most often" not in week_told(WeekCounts(2, 0, None))


def test_a_round_trip_is_reviewed_against_the_buy_and_sale_it_came_from(tmp_path: Path) -> None:
    """RB-795: a closed trip on the ledger is judged by the names and size of its own orders."""
    line = next(x for x in LINES if x.symbol == "IITU")
    ref, price, sell_day = "20261201-rsi2-IITU", Decimal(37), date(2026, 12, 10)

    def judged(name: str, shares: int, on: date, paid: str) -> ReviewLine | None:
        root = tmp_path / name
        root.mkdir()
        book_parts2.keep_size(root, Order(ref, line, 26, price, Decimal(1), Decimal(33)))
        buy = Fill("b.01", ref, "IITU", shares, Decimal(paid), on)
        sale = Fill("s.01", "20261210-rsi2-IITU-sale", "IITU", -shares, Decimal(40), sell_day)
        book._record(root, [buy, sale])
        return trade_review.judged(root, sale, buy)

    kept = judged("kept", 26, date(2026, 12, 1), "37")
    assert kept == ReviewLine("IITU", False, ())
    late = judged("late", 10, date(2026, 12, 2), "37.90")
    assert late == ReviewLine("IITU", True, ("entered late", "wrong size", "cost over model"))
