"""risk: the pre-trade gate refuses a new entry once the day's loss reaches 2% of capital, the
week's 5%, or the day's fourth new line is used (R-RUNNER-156); on paper a drawdown alerts."""

from __future__ import annotations

import random
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from desk import halt, orders
from desk.lines import Line
from desk.orders import Order, Refused, Sale, Settings
from desk.risk import Standing, fall_limit, open_risk_limit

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
    capital, cap = Decimal(100_000), Decimal("0.03")
    held = {"A": Decimal(1_000), "B": Decimal(1_000)}
    assert open_risk_limit(held, Decimal(1_000), capital, cap) is None  #: exactly 3,000
    refused = open_risk_limit(held, Decimal(1_001), capital, cap)
    assert refused is not None and "3%" in refused


def test_a_stop_above_its_price_never_makes_room_for_an_entry() -> None:
    capital, cap = Decimal(100_000), Decimal("0.03")
    over = {"A": Decimal(3_500)}
    assert open_risk_limit(over, Decimal(-600), capital, cap) is not None  #: added floors at 0
    assert (
        open_risk_limit({"A": Decimal(-500), "B": Decimal(3_000)}, Decimal(500), capital, cap)
        is not None  #: the gain is no room
    )


def test_the_gate_refuses_a_buy_past_three_percent_open_risk_and_lets_a_sale_through() -> None:
    wide = Settings(capital=Decimal(100_000))  #: 3% is 3,000 pounds at risk
    held = {"A": Decimal(2_000)}
    buy = _worth(_line("B", "B", 1), 3_000)  #: 3,000 shares x (1 - 0.5) = 1,500 at risk
    orders.gate(buy, wide, {}, risk={"A": Decimal(1_500)})  #: exactly 3,000
    with pytest.raises(Refused, match="open risk"):
        orders.gate(buy, wide, {}, risk=held)
    sale = Sale("s-A", Line("A", "LSE", "GBP", 1), 5)
    orders.gate(sale, wide, {"A": 5}, risk=held)
    dear = Order("o-U", Line("U", "US", "USD", 1), 3_000, Decimal(1), Decimal(2), Decimal("0.5"))
    with pytest.raises(Refused, match="open risk"):  #: 1,500 dollars at 2 pounds each is 3,000
        orders.gate(dear, wide, {}, risk={"A": Decimal(1)})
