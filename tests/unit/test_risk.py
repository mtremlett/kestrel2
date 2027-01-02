"""risk: the pre-trade gate refuses a new entry once the day's loss reaches 2% of capital, the
week's 5%, or the day's fourth new line is used (R-RUNNER-156); on paper a drawdown alerts."""

from __future__ import annotations

import random
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import book, book_parts2, halt, orders, risk
from desk.broker import Fill
from desk.lines import Line
from desk.orders import Order, Refused, Sale, Settings
from desk.risk import (
    Standing,
    Unrated,
    event_limit,
    fall_limit,
    lines_bought_too_often,
    next_send_moment,
    open_risk_limit,
)
from desk.venues import events

TEN_K = Settings(capital=Decimal(10_000))
NOW = datetime(2025, 11, 17, 10, tzinfo=UTC)


def _buy(symbol: str) -> Order:
    return Order(
        f"o-{symbol}", Line(symbol, "LSE", "GBP", 1), 10, Decimal(50), Decimal(1), Decimal(45)
    )


def _standing(day: int = 0, week: int = 0, lines: int = 0, fall: int = 0) -> Standing:
    return Standing(Decimal(day), Decimal(week), lines, Decimal(fall))


def test_a_book_15_percent_below_its_high_has_reached_the_fall_limit_and_a_pound_less_has_not() -> (
    None
):
    assert fall_limit(_standing(fall=1499), TEN_K.capital, TEN_K.peak_fall) is None
    assert "fall limit" in str(fall_limit(_standing(fall=1500), TEN_K.capital, TEN_K.peak_fall))
    orders.gate(_buy("A"), TEN_K, {}, _standing(fall=1499))
    with pytest.raises(Refused, match="fall limit"):
        orders.gate(_buy("A"), TEN_K, {}, _standing(fall=1500))
    orders.gate(Sale("s-A", Line("A", "LSE", "GBP", 1), 5), TEN_K, {"A": 5}, _standing(fall=9_000))


def test_a_paper_book_a_quarter_below_its_high_is_due_its_whole_sale_and_a_pound_less_is_not() -> (
    None
):
    from desk.risk import sale_due

    assert sale_due(_standing(fall=2499), TEN_K.capital) is None
    said = str(sale_due(_standing(fall=2500), TEN_K.capital))
    assert "25%" in said and "sale" in said


def test_the_gate_refuses_past_a_loss_limit_or_a_fifth_new_line_and_buys_under_all_three() -> None:
    orders.gate(_buy("A"), TEN_K, {}, _standing(399, 999, 3))  #: under all three buys
    for standing, named in (
        (_standing(day=400), "day-loss limit"),
        (_standing(week=1000), "week-loss limit"),
        (_standing(lines=4), "4 new lines"),
    ):
        with pytest.raises(Refused, match=named):
            orders.gate(_buy("A"), TEN_K, {}, standing)
    orders.gate(
        _buy("A"), TEN_K, {"A": 5}, _standing(lines=4)
    )  #: more of a held line is no new line
    with pytest.raises(Refused, match="400 pounds lost in the last session"):
        orders.gate(_buy("A"), TEN_K, {"A": 5}, _standing(day=400))
    with pytest.raises(ValueError, match="never below"):
        _standing(day=-1)
    with pytest.raises(ValueError, match="limits of"):
        Settings(Decimal(1), new_lines=0)


def test_no_sequence_of_fills_lets_a_fifth_new_line_or_a_buy_past_a_loss_limit_through() -> None:
    rng = random.Random(156)  # noqa: S311 - a repeatable test walk
    for _ in range(200):
        held: dict[str, int] = {}
        day = week = Decimal(0)
        lines = 0
        for _ in range(30):
            symbol = rng.choice("ABCDEFG")
            if rng.random() < 0.3:
                held.pop(symbol, None)  #: sold
                day, week = day + rng.randint(0, 90), week + rng.randint(0, 90)
                continue
            standing = Standing(day, week, lines)
            try:
                orders.gate(_buy(symbol), TEN_K, held, standing)
            except Refused:
                continue
            assert (
                day < TEN_K.capital * TEN_K.day_loss and week < TEN_K.capital * TEN_K.week_loss
            ), "a buy went through past a loss limit"
            lines += symbol not in held
            held[symbol] = held.get(symbol, 0) + 10
            assert lines <= 4, "a fifth new line went through"


def test_on_paper_a_drawdown_alerts_and_records_would_have_halted_and_never_halts(
    tmp_path: Path,
) -> None:
    assert halt.drawdown(tmp_path, NOW, _standing(199, 499), TEN_K) is None
    alert = halt.drawdown(tmp_path, NOW, _standing(day=450), TEN_K)
    assert alert is not None and "DRAWDOWN ALERT" in alert and "day-loss limit" in alert
    assert halt.drawdown(tmp_path, NOW, _standing(day=450), TEN_K) == alert  #: once recorded
    assert len((tmp_path / halt.WOULD).read_text(encoding="utf-8").splitlines()) == 2
    assert "week-loss limit" in str(halt.drawdown(tmp_path, NOW, _standing(week=1100), TEN_K))
    assert halt.kept(tmp_path) == halt.in_force(tmp_path) == ()  #: no halt, so it still trades
    orders.gate(_buy("A"), TEN_K, {})  #: and nothing in the gate stopped it


def _line(symbol: str, underlying: str, leverage: int) -> Line:
    return Line(symbol, "LSE", "GBP", leverage, underlying=underlying)


def _worth(line: Line, pounds: int) -> Order:
    return Order("o-" + line.symbol, line, pounds, Decimal(1), Decimal(1), Decimal("0.5"))


def test_a_buy_taking_one_underlying_over_40_percent_is_refused_at_its_leverage() -> None:
    wide = Settings(capital=Decimal(1_000_000))  #: the room of a fifth is not the limit here
    held = {"SPX": Decimal(350_000)}  #: 35% of the capital in the S&P 500
    with pytest.raises(Refused, match="SPX exposure"):  #: 2% at 3x is 6%: 41% in all
        orders.gate(_worth(_line("3SPX", "SPX", 3), 20_000), wide, {}, exposure=held)
    orders.gate(_worth(_line("3OIL", "OIL", 3), 20_000), wide, {}, exposure=held)
    orders.gate(_worth(_line("3SPX", "SPX", 3), 16_000), wide, {}, exposure=held)  #: 40.0%


def test_no_sequence_of_buys_takes_an_underlying_over_40_percent() -> None:
    rng = random.Random(158)  # noqa: S311 - a repeatable test walk
    wide = Settings(capital=Decimal(1_000_000))
    exposure: dict[str, Decimal] = {}
    for _ in range(300):
        line = _line(rng.choice("AB"), rng.choice(["X", "Y"]), rng.randint(1, 3))
        order = _worth(line, rng.randint(1, 60_000))
        try:
            orders.gate(order, wide, {}, exposure=exposure)
        except Refused:
            continue
        exposure[line.underlying] = (
            exposure.get(line.underlying, Decimal(0)) + order.quantity * line.leverage
        )
        assert max(exposure.values()) <= 400_000


def test_a_new_entry_past_three_percent_open_risk_is_refused() -> None:
    capital, cap = Decimal(100_000), TEN_K.open_risk
    held = {"A": Decimal(1_000), "B": Decimal(1_000)}
    assert open_risk_limit(held, Decimal(1_000), capital, cap) is None  #: exactly 3,000
    refused = open_risk_limit(held, Decimal(1_001), capital, cap)
    assert refused is not None and "3%" in refused
    three, shares = (
        {"A": Decimal(100), "B": Decimal(100), "C": Decimal(50)},
        dict.fromkeys("ABC", 10),
    )
    orders.gate(_buy("D"), TEN_K, shares, at_risk=three)  #: 250 held + a fourth's 50: 300, at 3%
    with pytest.raises(Refused, match="no buy past 301 pounds of open risk, over 3%"):
        orders.gate(_buy("D"), TEN_K, shares, at_risk={**three, "C": Decimal(51)})
    orders.gate(Sale("s-A", _buy("A").line, 10), TEN_K, shares, at_risk={"A": Decimal(9_999)})


def test_each_held_line_is_at_risk_its_shares_times_buy_less_kept_stop(tmp_path: Path) -> None:
    usd, day = Line("B", "US", "USD", 1), date(2025, 11, 17)
    a = Order("20251117-trend-A", _buy("A").line, 117, Decimal(60), Decimal(1), Decimal(50))
    b = Order("20251117-trend-B", usd, 100, Decimal(30), Decimal("0.8"), Decimal(5))
    for order in (a, b, a):  #: a buy's stop and rate are kept once
        book_parts2.rest(tmp_path, order)
    bought = [
        Fill(f"x{o.line.symbol}", o.order_id, o.line.symbol, o.quantity, o.price, day)
        for o in (a, b)
    ]
    book._record(tmp_path, [*bought, Fill("xC", "20251117-trend-C", "C", 10, Decimal(9), day)])
    held, c = (
        {"A": 117, "B": 100},
        Order("20251118-trend-C", replace(usd, symbol="C"), 1, Decimal(9), Decimal(1), Decimal(8)),
    )
    risk = book_parts2.at_risk(tmp_path, held, c, book.kind)
    assert risk == {"A": Decimal(1_170), "B": Decimal(2_000)}  #: 117 x 10 and 100 x 25 x 0.8
    assert sum(r for r in risk.values() if not isinstance(r, Unrated)) == 3_170
    unrated = book_parts2.at_risk(tmp_path, {**held, "C": 10}, c, book.kind)
    assert unrated is not None and unrated["C"] == Unrated("USD"), "no rate kept: never guessed"
    assert open_risk_limit(unrated, Decimal(1), Decimal(1e6), Decimal("0.03")) is not None
    assert book_parts2.at_risk(tmp_path, held, Sale("s-A", a.line, 1), book.kind) is None


def test_a_stop_above_its_price_never_makes_room_for_an_entry() -> None:
    capital, cap = Decimal(100_000), Decimal("0.03")
    over = {"A": Decimal(3_500)}
    assert open_risk_limit(over, Decimal(-600), capital, cap) is not None  #: added floors at 0
    assert (
        open_risk_limit({"A": Decimal(-500), "B": Decimal(3_000)}, Decimal(500), capital, cap)
        is not None  #: the gain is no room
    )


def test_a_day_with_a_known_event_is_a_limit_named_by_its_event() -> None:
    assert event_limit(events("US", date(2026, 12, 8))) is None
    assert "event limit" in str(event_limit(events("US", date(2026, 12, 9))))
    assert "FOMC" in str(event_limit(events("US", date(2026, 12, 9))))
    assert "BoE and rebalance" in str(event_limit(("BoE", "rebalance")))


def test_the_eleventh_order_in_a_rolling_minute_is_told_to_wait_until_the_first_leaves_it() -> None:
    t0 = datetime(2026, 12, 17, 9, 0, tzinfo=UTC)
    sent = tuple(t0 + timedelta(seconds=i) for i in range(12))  #: orders, cancels, stop moves alike
    assert next_send_moment(sent[:10], sent[9]) == sent[0] + timedelta(minutes=1)
    assert next_send_moment(sent[:11], sent[10]) == sent[1] + timedelta(minutes=1)
    assert next_send_moment(sent[:9], sent[9]) == sent[9]
    later = t0 + timedelta(minutes=5)
    assert next_send_moment(sent, later) == later


def test_a_line_whose_buys_filled_four_times_in_a_day_is_named() -> None:
    def fill(n: int, symbol: str, qty: int = 1) -> Fill:
        return Fill(f"e{symbol}{n}", f"o{symbol}{n}", symbol, qty, Decimal(10), date(2026, 12, 17))

    fills = tuple(fill(n, "AAA") for n in range(4)) + tuple(fill(n, "BBB") for n in range(3))
    assert lines_bought_too_often(fills) == ("AAA",)
    assert lines_bought_too_often((*fills, fill(9, "AAA", -1), fill(9, "BBB", -1))) == ("AAA",)
    parts = tuple(
        Fill(f"x{n}", "oPART", "CCC", 1, Decimal(10), date(2026, 12, 17)) for n in range(4)
    )
    assert lines_bought_too_often(parts) == ()  #: one order filled in four parts is one buy
    assert lines_bought_too_often(fills[:3] + (fill(9, "AAA", -1),) * 5) == ()


def test_a_five_times_buy_is_refused_when_its_market_swings_fifteen_per_cent_a_year_or_more() -> (
    None
):
    wild = tuple(0.01575 * (-1) ** n for n in range(20))
    calm = tuple(0.0063 * (-1) ** n for n in range(20))
    refused = risk.five_times_refusal(Decimal(5), wild)
    assert refused is not None and "15%" in refused
    assert risk.five_times_refusal(Decimal(3), wild) is None
    assert risk.five_times_refusal(Decimal(5), calm) is None
    with pytest.raises(ValueError, match="20 daily returns"):
        risk.five_times_refusal(Decimal(5), wild[:5])


def test_a_five_times_buy_whose_moves_hold_a_not_a_number_is_refused_by_name() -> None:
    calm = tuple(0.001 if i % 2 else -0.001 for i in range(20))
    assert risk.five_times_refusal(Decimal(5), calm) is None
    broken = calm[:10] + (float("nan"),) + calm[11:]
    refused = risk.five_times_refusal(Decimal(5), broken)
    assert refused is not None and "not a number" in refused


def test_a_restart_after_the_whole_book_sale_waits_for_twenty_days_the_index_over_its_average_and_a_written_cause() -> (  # noqa: E501 - the check is named by the card
    None
):
    above, average = Decimal("5100"), Decimal("5000")
    early = risk.restart_refused(risk.Restart(19, above, average, cause_written=True))
    assert early is not None and "20 trading days" in early
    below = risk.restart_refused(risk.Restart(20, Decimal("4900"), average, cause_written=True))
    assert below is not None and "200-day average" in below
    unwritten = risk.restart_refused(risk.Restart(20, above, average, cause_written=False))
    assert unwritten is not None and "cause" in unwritten
    assert risk.restart_refused(risk.Restart(20, above, average, cause_written=True)) is None
    allbad = risk.restart_refused(risk.Restart(0, average, average, cause_written=False))
    assert allbad is not None and allbad.count(";") == 2


def test_a_book_back_inside_the_fall_limit_is_refused_a_buy_until_the_restart_rule_says_yes_and_may_always_sell() -> (  # noqa: E501 - the check is named by the card
    None
):
    above, average = Decimal("5100"), Decimal("5000")
    early = risk.Restart(19, above, average, cause_written=True)
    waiting = replace(_standing(fall=100), restart=early)
    with pytest.raises(Refused, match="restart refused"):
        orders.gate(_buy("A"), TEN_K, {}, waiting)
    orders.gate(Sale("s-A", Line("A", "LSE", "GBP", 1), 5), TEN_K, {"A": 5}, waiting)
    ready = replace(waiting, restart=risk.Restart(20, above, average, cause_written=True))
    orders.gate(_buy("A"), TEN_K, {}, ready)
    orders.gate(_buy("A"), TEN_K, {}, _standing(fall=100))


def test_buying_after_a_big_fall_is_at_half_size_until_sixty_days_have_passed_and_the_pot_is_up() -> (  # noqa: E501 - the check is named by the card
    None
):
    """His 22 Dec rule: half size from the restart; full after 60 trading days with the pot up."""
    began, half, whole = Decimal(180_000), Decimal("0.5"), Decimal(1)
    cases = ((0, 1, half), (59, 1, half), (60, 1, whole), (60, 0, half), (200, 0, half),
             (60, -1, half))  # fmt: skip
    for days, up, share in cases:
        got = risk.restart_size(days_since_restart=days, worth=began + up, restarted_at=began)
        assert got == share, (days, up)
    with pytest.raises(ValueError, match="days since"):
        risk.restart_size(days_since_restart=-1, worth=began, restarted_at=began)


def test_the_gate_refuses_a_buy_over_half_its_room_while_buying_is_new_after_a_big_fall() -> None:
    """A line's room is 2,000 pounds of the 10,000, so half is 1,000: twenty shares at 50."""
    line = _buy("A").line

    def ask(shares: int, held: int, days: int, up: int) -> None:
        back = risk.Resumed(days, TEN_K.capital + up, TEN_K.capital)
        buy = replace(_buy("A"), quantity=shares)
        orders.gate(buy, TEN_K, {"A": held} if held else {}, replace(_standing(), resumed=back))

    ask(20, 0, 59, 1)
    ask(10, 10, 59, 1)
    for shares, held, days, up in ((21, 0, 59, 1), (11, 10, 59, 1), (21, 0, 60, 0)):
        with pytest.raises(Refused, match="1000.0 pounds allowed .* after buying began again"):
            ask(shares, held, days, up)
    ask(21, 0, 60, 1)
    orders.gate(replace(_buy("A"), quantity=21), TEN_K, {}, _standing())
    behind = replace(_standing(), resumed=risk.Resumed(0, Decimal(1), TEN_K.capital))
    orders.gate(Sale("s-A", line, 30), TEN_K, {"A": 30}, behind)


def test_a_second_big_fall_inside_twelve_months_refuses_every_buy_until_he_signs() -> None:
    first, second = date(2026, 3, 2), date(2027, 3, 1)
    ready = risk.Restart(20, Decimal("5100"), Decimal("5000"), cause_written=True)
    twice = replace(ready, falls=(first, second))
    for unsigned in (None, date(2027, 2, 28)):
        refused = risk.restart_refused(replace(twice, signed=unsigned))
        assert refused is not None and "signature" in refused
    signed = replace(twice, signed=second)
    for allowed in (
        signed,
        replace(ready, falls=(first, date(2027, 3, 2))),
        replace(ready, falls=(second,)),
    ):
        assert risk.restart_refused(allowed) is None
    uncaused = risk.restart_refused(replace(signed, cause_written=False))
    assert uncaused is not None and "cause" in uncaused
