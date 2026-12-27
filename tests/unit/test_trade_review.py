"""The review line of a closed paper trade, judged against its own rule."""

from dataclasses import replace
from datetime import date
from decimal import Decimal

from desk import trade_review
from desk.book_fills import RoundTrip
from desk.broker import Fill
from desk.lines import LINES
from desk.orders import Charges, Order, Sale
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


def test_a_round_trip_is_reviewed_against_the_buy_and_sale_it_came_from() -> None:
    """RB-795: nothing calls the review; a closed trip from the book is judged by its orders."""
    line = next(x for x in LINES if x.currency == "GBP")
    buy_day, sell_day = date(2026, 12, 1), date(2026, 12, 10)
    price, stop = Decimal(10), Decimal(9)
    bought = Order("20261201-rsi2-X", line, 26, price, Decimal(1), stop, session=buy_day)
    sold = Sale("20261210-rsi2-X", line, 26, session=sell_day)
    costs = Charges(Decimal(2), Decimal(1), Decimal(0), Decimal(0), Decimal(0))

    def trip(shares: int, on: date) -> RoundTrip:
        buy = Fill("e1", bought.order_id, line.symbol, shares, price, on)
        sell = Fill("e2", sold.order_id, line.symbol, -shares, Decimal(11), sell_day)
        return RoundTrip(buy, sell, Decimal(shares), costs, Decimal(shares) - costs.total)

    kept = trade_review.of_trip(trip(26, buy_day), bought, sold, Decimal(3), Decimal(26))
    assert (kept.entered, kept.exited) == (buy_day, sell_day)
    assert (kept.shares, kept.cost, kept.risked) == (26, Decimal(3), Decimal(26))
    assert trade_review.review(kept).broken is False
    short = trip(10, date(2026, 12, 2))
    late = trade_review.review(trade_review.of_trip(short, bought, sold, Decimal(2), Decimal(26)))
    assert late.broken
    assert late.causes == ("entered late", "wrong size", "cost over model")
