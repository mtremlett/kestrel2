"""orders: a fifth of the capital to each holding, counted at what the line controls, a stop
where its market has fallen 10%, and Interactive Brokers UK's fixed fees (his ruling of 13
November 2026, docs/DECISIONS.md)."""

from __future__ import annotations

import ast
import re
from collections.abc import Mapping
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from desk import orders, orders_parts, orders_size, orders_stop
from desk.broker import Fill
from desk.lines import STAMP_DUTY, TRADED, Line
from desk.store import Bar
from desk.strategy import Action, Decision

DECISIONS = Path(__file__).resolve().parents[2] / "docs" / "DECISIONS.md"
#: IBKR UK's FIXED London plan, the desk's until his switch to Tiered (Fri 4 Dec): 0.05%, at least
#: 3 of the line's currency, no venue fees; the desk's own rows with those figures. A world whose
#: figures were worked by hand at it is judged at it (`at_fees`), so a schedule change breaks none
_FIXED = replace(
    orders_parts.FEES["LSE", "GBP"],
    minimum=Decimal(3),
    market=Decimal(0),
    market_least=Decimal(0),
    clearing=Decimal(0),
)
FIXED = {**orders_parts.FEES, ("LSE", "GBP"): _FIXED, ("LSE", "USD"): _FIXED}


def at_fees(monkeypatch: pytest.MonkeyPatch, fees: Mapping[tuple[str, str], object]) -> None:
    """The fee schedule given, in its one home and where the orders read it."""
    for module in (orders, orders_parts):
        monkeypatch.setattr(module, "FEES", fees)


PLAIN, THREE_X, FIVE_X = (
    Line("P", "LSE", "GBP", 1),
    Line("T", "LSE", "GBP", 3),
    Line("X", "LSE", "GBP", 5),
)
DOLLAR = Line("D", "US", "USD", 1)
TEN_K = orders.Settings(capital=Decimal(10_000))
ON = date(2025, 11, 14)


def _buy(line: Line) -> Decision:
    return Decision("rule", line.symbol, ON, Action.BUY)


def _order(line: Line, quantity: int, price: str, fx: str = "1") -> orders.Order:
    return orders.Order("o", line, quantity, Decimal(price), Decimal(fx), Decimal("0.01"))


def test_an_order_is_a_market_order_or_a_limit_at_a_positive_price_and_a_price_of_zero_is_refused() -> (  # noqa: E501
    None
):
    assert _order(PLAIN, 1, "10").limit is None
    assert replace(_order(PLAIN, 1, "10"), limit=Decimal("9.5")).limit == Decimal("9.5")
    for bad in ("0", "-1"):
        with pytest.raises(ValueError, match="on P: limit"):
            replace(_order(PLAIN, 1, "10"), limit=Decimal(bad))


def test_an_order_or_a_sale_of_anything_but_whole_shares_is_refused_by_name() -> None:
    for made in (_order(PLAIN, 1, "10"), orders.Sale("s-1", PLAIN, 1)):
        for shares in (2.5, Decimal("0.5")):
            with pytest.raises(ValueError, match=f"{made.order_id}.*whole shares"):
                replace(made, quantity=shares)  # type: ignore[arg-type]  # the fault planted


def test_a_holding_is_a_fifth_of_the_capital_counted_at_what_the_line_controls() -> None:
    for line, fx, room in (
        (PLAIN, "1", Decimal(2000)),
        (THREE_X, "1", Decimal(2000) / 3),
        (FIVE_X, "1", Decimal(200)),
        (DOLLAR, "0.79", Decimal(2000)),
    ):
        order = orders.size(_buy(line), line, Decimal("7.30"), Decimal(fx), TEN_K, {})
        more = _order(line, order.quantity + 1, "7.30", fx)
        assert orders.cost(order) <= room < orders.cost(more), line
        orders.gate(order, TEN_K, {})
        with pytest.raises(orders.Refused, match="a fifth|2%"):
            orders.gate(more, TEN_K, {})
    exact = orders.size(_buy(PLAIN), PLAIN, Decimal("0.01"), Decimal(1), TEN_K, {})  #: + 1.17 fees
    assert (
        orders.cost(exact) == 2000 and exact.quantity == 199_883
    ), "a cost of exactly the room fits"
    orders.gate(exact, TEN_K, {})
    held = {"V": 10, "W": 10, "X": 10, "P": 998}  #: four holdings, P's 998 of its 1998 at a pound
    assert orders.size(_buy(PLAIN), PLAIN, Decimal(1), Decimal(1), TEN_K, held).quantity == 1000
    assert orders.size(_buy(PLAIN), PLAIN, Decimal(2), Decimal(1), TEN_K, held).quantity == 1
    for full, why in (
        ({"P": 1998}, "no room"),
        ({f"S{n}": 1 for n in range(20)}, "20 holdings already"),
    ):
        with pytest.raises(orders.Refused, match=why):
            orders.size(_buy(PLAIN), PLAIN, Decimal(1), Decimal(1), TEN_K, full)


def test_a_sized_order_keeps_each_limit_it_was_sized_by() -> None:
    held = {"V": 10, "W": 10, "X": 10, "P": 998}
    bought = orders.size(_buy(PLAIN), PLAIN, Decimal(1), Decimal(1), TEN_K, held)
    sized = bought.sized
    assert sized is not None
    assert (sized.room, sized.fits, sized.held, bought.quantity) == (Decimal(2000), 1998, 998, 1000)
    assert (sized.at_risk, sized.liquid) == (None, None)


def test_a_buy_is_refused_when_the_live_price_is_at_or_under_its_stop() -> None:
    nvda = orders.size(_buy(DOLLAR), DOLLAR, Decimal("145.98"), Decimal("0.79"), TEN_K, {})
    for live, gone in ((Decimal("130"), True), (nvda.stop, True), (Decimal("131.39"), False)):
        order = replace(nvda, market=live)
        if gone:
            with pytest.raises(orders.Refused, match="emergency rule"):
                orders.gate(order, TEN_K, {})
        else:
            orders.gate(order, TEN_K, {})


def test_an_order_sized_on_a_price_far_from_its_lines_latest_is_refused_by_name_and_a_near_one_goes() -> (  # noqa: E501
    None
):
    base = _order(PLAIN, 10, "100")
    with pytest.raises(orders.Refused, match=r"P sized on 100.*83\.3"):
        orders.gate(replace(base, market=Decimal("100") / Decimal("1.2")), TEN_K, {})
    orders.gate(replace(base, market=Decimal("100") / Decimal("1.05")), TEN_K, {})


def test_the_first_stop_is_under_the_live_price_and_a_gap_past_the_signals_is_refused() -> None:
    def sized(live: str | None) -> orders.Order:
        market = None if live is None else Decimal(live)
        return orders.size(
            _buy(DOLLAR), DOLLAR, Decimal("145.98"), Decimal("0.79"), TEN_K, {}, market
        )

    assert sized("140").stop == Decimal("126.0")
    assert sized("150").stop == sized(None).stop
    gapped_up = orders.size(_buy(PLAIN), PLAIN, Decimal(100), Decimal(1), TEN_K, {}, Decimal(130))
    live_cost = orders.cost(replace(gapped_up, price=Decimal(130)))
    assert live_cost <= Decimal(2000), "a live price 30% over sizes within the room"
    assert gapped_up.quantity == 15 and gapped_up.price == Decimal(100)
    with pytest.raises(orders.Refused, match="emergency rule"):
        sized("130")


def test_the_stop_sits_where_the_market_under_the_line_has_fallen_ten_percent() -> None:
    plain = orders.size(_buy(PLAIN), PLAIN, Decimal("50.25"), Decimal(1), TEN_K, {})
    stops = [
        orders.size(_buy(x), x, Decimal("50.25"), Decimal(1), TEN_K, {}).stop
        for x in (THREE_X, FIVE_X)
    ]
    assert [plain.stop, *stops] == [Decimal("45.225"), Decimal("35.175"), Decimal("25.125")]
    with pytest.raises(ValueError, match="empties"):
        orders.size(_buy(PLAIN), replace(PLAIN, leverage=10), Decimal(10), Decimal(1), TEN_K, {})
    assert orders.STOP_FALL / orders.HOLDINGS < orders.GAP_LOSS, "a gap may cost more than a stop"
    assert plain.order_id == "20251114-rule-P", "the same decision must make the same order"
    rested = [
        orders.size(_buy(PLAIN), PLAIN, Decimal("50.25"), Decimal(1), TEN_K, {}, level=Decimal(x))
        for x in ("48", "40")
    ]  #: a rule's tighter level rests; one looser than the 10% floor never does
    assert [o.stop for o in rested] == [Decimal(48), Decimal("45.225")]
    for bad in ("0", "-1", "50.25"):  #: no level, a negative one, one at the price: refused loudly
        with pytest.raises(ValueError, match="stop level"):
            orders.size(
                _buy(PLAIN), PLAIN, Decimal("50.25"), Decimal(1), TEN_K, {}, level=Decimal(bad)
            )
    with pytest.raises(orders.Refused, match="emergency"):  #: a gapped market under the level
        orders.size(
            _buy(PLAIN),
            PLAIN,
            Decimal("50.25"),
            Decimal(1),
            TEN_K,
            {},
            Decimal("47"),
            level=Decimal(48),
        )


def test_a_gap_that_jumps_the_stop_is_held_against_the_loss_limit() -> None:
    order = _order(PLAIN, 100, "100")  #: 10,000 pounds bought; capital 10,000, limit 500
    assert orders.gap_loss(order, Decimal("96")) == 400 and not orders.gapped(
        order, Decimal(96), TEN_K
    )
    assert orders.gapped(order, Decimal("94"), TEN_K), "600 pounds lost is over 5%"
    assert orders.gap_loss(order, Decimal("105")) == 0, "a sale above the price loses nothing"


def test_the_stop_of_a_fill_is_ten_percent_under_the_fill_not_the_signal_close() -> None:
    signal = orders.size(_buy(PLAIN), PLAIN, Decimal("111.62"), Decimal(1), TEN_K, {})
    assert signal.stop == Decimal("100.458"), "sizing stays on the signal close"
    assert orders.stop_under(PLAIN, Decimal("104.92")) == Decimal("94.428"), "gap down"
    assert orders.stop_under(PLAIN, Decimal("120")) == Decimal("108"), "gap up"
    assert orders.stop_under(THREE_X, Decimal("100")) == Decimal("70")


def test_every_cost_of_a_leg_is_charged_line_by_line_from_the_one_model() -> None:
    #: London: 0.05% of the value, at least 1 pound; the LSE's 0.0045%, at least 0.11; 0.06 clearing
    assert orders.cost(_order(PLAIN, 100, "10")) == Decimal("1001.17")
    assert orders.cost(_order(PLAIN, 1000, "10")) == Decimal("10005.51")
    #: US: half a cent a share, at least a dollar, at most 1% of the value; then 0.03% on the
    #: rate for every dollar bought, the commission's included
    rate = Decimal("0.8") * Decimal("1.0003")
    assert orders.cost(_order(DOLLAR, 100, "10", "0.8")) == Decimal(1001) * rate
    assert orders.cost(_order(DOLLAR, 1000, "10", "0.8")) == Decimal(10005) * rate
    assert orders.cost(_order(DOLLAR, 10, "5", "0.8")) == Decimal("50.5") * rate
    #: a UK share's purchase pays half of one per cent in tax, and its sale none; every leg
    #: loses 0.11% to the spread and as much to slippage (a plain London line 0.07%, a US one
    #: 0.085%), each times the line's leverage, and a stop's sale slips three times as far
    share, pound = replace(THREE_X, uk_tax=STAMP_DUTY), Decimal(1)
    assert orders.cost(_order(share, 1000, "10")) == Decimal("10055.51"), "the tax is cash it takes"
    quoted = _order(Line("I", "LSE", "USD", 1, STAMP_DUTY), 1000, "10", "0.8")
    paid = Decimal(10055) * Decimal("0.8") + Decimal("0.42")  #: the venue's 0.42 are pounds
    assert orders.cost(quoted) == paid * Decimal("1.0003"), "a tax paid in dollars is converted"
    assert [orders.charges(share, leg, 1000, Decimal(10), pound) for leg in orders.Leg] == [
        _charges("5.51 33 33 0 50"),
        _charges("5.51 33 33 0 0"),
        _charges("5.51 33 99 0 0"),
    ]
    #: a US sale pays its regulators too, 20.60 dollars a million sold and 0.0195 cents a
    #: share, at most 9.79 dollars; the dollars left are converted
    sold = orders.charges(DOLLAR, orders.Leg.SALE, 1000, Decimal(10), Decimal("0.8"))
    assert sold == _charges("4.3208 6.8 6.8 2.39870376 0"), "5.401 dollars; 9994.599 converted"
    penny = orders.charges(DOLLAR, orders.Leg.STOP, 100_000, Decimal(1), pound)
    assert penny.commission == Decimal("511.85"), "500, 2.06 and the most of 9.79"
    capped = orders.charges(DOLLAR, orders.Leg.SALE, 10, Decimal(5), pound).commission
    assert capped == Decimal("0.50298"), "the 1% caps the commission, never the regulators' fees"
    with pytest.raises(ValueError, match="-5 shares sold"):
        orders.charges(DOLLAR, orders.Leg.SALE, -5, Decimal(10), pound)
    assert (sold + sold).part(1, 2) == sold
    taxed = orders.charges(share, orders.Leg.BUY, 1000, Decimal(10), pound)
    assert (taxed + sold).total == Decimal("141.82950376"), "121.51 and 20.31950376: all five lines"
    assert [orders.leg_of(name, n) for name, n in (("o-stop", 5), ("o", -5), ("o-stop", -5))] == [
        *orders.Leg
    ], "a fill's leg is read from its shares, and its stop's id"


def test_the_fee_schedule_is_the_plan_the_paper_account_charges() -> None:
    #: MEASURED 3 Dec 2026 from the paper account's commission reports: 47 London fills, from
    #: 1 to 437 shares, each charged exactly 3 pounds, the FIXED plan's minimum. From Fri 4 Dec
    #: his switch put the account on Tiered (DECISIONS, 5 Dec), so the same fills now cost the
    #: Tiered pound, the LSE's 0.11 and 0.06 clearing; a Tiered fill's report is not yet read
    for shares, price in (
        (1, "10.698"),
        (186, "10.704"),
        (36, "54.72"),
        (57, "34.91"),
        (437, "4.114"),
    ):
        assert orders.charges(
            PLAIN, orders.Leg.BUY, shares, Decimal(price), Decimal(1)
        ).commission == Decimal("1.17")


def test_an_intraday_trade_pays_its_lines_own_quoted_spread_and_a_line_without_one_is_refused() -> (
    None
):
    nvda, price, fx = Line("NVDA", "US", "USD", 1), Decimal(100), Decimal("0.8")
    for leg in (orders.Leg.BUY, orders.Leg.SALE):
        plain = orders.charges(nvda, leg, 1000, price, fx)
        own = orders.charges(nvda, leg, 1000, price, fx, quoted=True)
        figure = Decimal("0.000402") * 1000 * price * fx
        assert (own.spread, own.slippage) == (figure, figure), "its figure twice over"
        assert (own.commission, own.currency) == (plain.commission, plain.currency)
        assert plain.spread == Decimal("0.00085") * 1000 * price * fx, "asked for nothing: its type"
    stop = orders.charges(nvda, orders.Leg.STOP, 1000, price, fx, quoted=True)
    assert stop.slippage == 3 * stop.spread, "a stop still slips three times as far"
    with pytest.raises(ValueError, match="ZZZ: no quoted spread"):
        orders.charges(Line("ZZZ", "US", "USD", 1), orders.Leg.BUY, 10, price, fx, quoted=True)


def _charges(lines: str) -> orders.Charges:
    return orders.Charges(*map(Decimal, lines.split()))


def test_only_a_buy_for_its_own_line_is_sized_and_a_share_must_be_affordable() -> None:
    sell = Decision("rule", PLAIN.symbol, ON, Action.SELL)
    for decision, line in ((sell, PLAIN), (_buy(DOLLAR), PLAIN)):
        with pytest.raises(ValueError, match="buy"):
            orders.size(decision, line, Decimal(10), Decimal(1), TEN_K, {})
    assert orders.size(_buy(PLAIN), PLAIN, Decimal(10), Decimal(1), TEN_K, {}).session == ON
    with pytest.raises(orders.Refused, match="one share"):
        orders.size(_buy(PLAIN), PLAIN, Decimal(10), Decimal(1), orders.Settings(Decimal(55)), {})
    for line, fx in ((DOLLAR, "0"), (PLAIN, "0.8")):
        with pytest.raises(ValueError, match="exchange rate"):
            _order(line, 1, "10", fx)
    for leverage in (0, Decimal("2.5"), True):
        with pytest.raises(ValueError, match="leverage"):
            Line("Z", "US", "USD", leverage)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="quoted"):
        Line("Z", "LSE", "gbp", 1)
    for capital in ("Infinity", "0"):
        with pytest.raises(ValueError, match="capital"):
            orders.Settings(Decimal(capital))


def test_a_sale_passes_the_gate_only_for_shares_the_book_holds() -> None:
    sale = orders.Sale("s", PLAIN, 10)
    orders.gate(sale, TEN_K, {"P": 10, "Q": 1, "R": 1, "S": 1, "T": 1})
    for held in ({"P": 9}, {}):
        with pytest.raises(orders.Refused, match="long only"):
            orders.gate(sale, TEN_K, held)
    with pytest.raises(ValueError, match="shares"):
        orders.Sale("s", PLAIN, 0)
    assert orders.strategy_of(orders.order_id_of(_buy(PLAIN))) == "rule"
    for bad in ("", "garbage", "20261116-rule", "20261116--P"):
        with pytest.raises(ValueError, match="no strategy can be read"):
            orders.strategy_of(bad)


def test_no_position_is_above_a_hundredth_of_the_twenty_day_traded_value() -> None:
    bar = Bar(ON, Decimal(1), Decimal(1), Decimal(1), Decimal(1), 1000)
    traded = orders.traded_value([bar] * 25, Decimal(1))
    assert traded == 20000  #: only the last twenty bars count
    one = Decimal(1)
    assert orders.size(_buy(PLAIN), PLAIN, one, one, TEN_K, {}, None, traded).quantity == 200
    with pytest.raises(orders.Refused, match="no room"):
        orders.size(_buy(PLAIN), PLAIN, one, one, TEN_K, {PLAIN.symbol: 200}, None, traded)
    big = replace(orders.size(_buy(PLAIN), PLAIN, one, one, TEN_K, {}), quantity=201)
    with pytest.raises(orders.Refused, match="over 1%"):
        orders.gate(big, TEN_K, {}, traded=traded)


def test_a_trade_expected_to_gain_under_twice_its_round_trip_cost_is_flagged() -> None:
    order = _order(PLAIN, 100, "10")
    trip = sum(
        (
            orders.charges(PLAIN, leg, 100, Decimal(10), Decimal(1)).total
            for leg in (orders.Leg.BUY, orders.Leg.SALE)
        ),
        Decimal(0),
    )
    assert trip > 0
    assert orders.thin(order, 2 * trip - Decimal("0.01"))
    assert not orders.thin(order, 2 * trip)


def test_the_zoo_is_refused_at_its_21st_line_and_the_desk_at_its_6th() -> None:
    zoo = orders.ZOO_ROOM
    assert (zoo.capital, zoo.new_lines, zoo.lines) == (Decimal(5_000), 20, 20)
    assert orders.size(_buy(PLAIN), PLAIN, Decimal(1), Decimal(1), orders.ZOO_DAY, {}).quantity
    twenty = {f"S{n}": 1 for n in range(20)}
    orders.gate(_order(PLAIN, 1, "1"), zoo, {f"S{n}": 1 for n in range(19)})  # a 20th line
    with pytest.raises(orders.Refused, match="20 holdings already, at most 20"):
        orders.gate(_order(PLAIN, 1, "1"), zoo, twenty)  # a 21st
    with pytest.raises(orders.Refused, match="20 holdings already, at most 20"):
        orders.gate(_order(PLAIN, 1, "1"), TEN_K, twenty)  # the desk's 21st


def test_the_expected_gain_is_the_mean_daily_move_on_the_orders_shares() -> None:
    bars = [Bar(date(2026, 1, 1 + i), *(Decimal(10 + i % 2),) * 4, 10) for i in range(5)]
    assert orders.expected_gain(bars, _order(PLAIN, 100, "10")) == 100


def test_a_zoo_rules_stop_is_two_atrs_under_the_price_and_never_under_the_ten_percent_floor() -> (
    None
):
    def calm(range_: str) -> list[Bar]:
        return [
            Bar(ON, Decimal(100), Decimal(100 + int(range_)), Decimal(100), Decimal(100), 9)
        ] * 15

    price = Decimal(100)
    assert orders.zoo_level(PLAIN, price, calm("2")) == Decimal(96), "2 x ATR(14) of 2 under"
    assert orders.zoo_level(PLAIN, price, calm("8")) == Decimal(
        90
    ), "a wider one stops at the floor"
    assert orders.zoo_level(PLAIN, price, calm("0")) == Decimal(90), "no range keeps the floor"
    assert orders.zoo_level(PLAIN, price, calm("2")[:14]) == Decimal(90), "short of 15 bars"
    assert (
        orders.size(_buy(PLAIN), PLAIN, price, Decimal(1), TEN_K, {}, level=Decimal(96)).stop == 96
    )


def test_the_desks_atr_is_the_mean_true_range_of_its_window() -> None:
    flat = [Bar(ON, *(Decimal(100),) * 4, 9)] * 23
    wide = [Bar(ON, Decimal(100), Decimal(101), Decimal(99), Decimal(100), 9)] * 23
    assert orders.atr(PLAIN, wide, 14) == orders.atr(PLAIN, wide, 22) == 2
    gap = [*flat, Bar(ON, *(Decimal(110),) * 4, 9)]
    assert (
        orders.atr(PLAIN, gap, 22) == Decimal(10) / 22
    ), "a gap day's range runs from the prior close"
    with pytest.raises(ValueError, match="P: 14 bars, an ATR.14. needs 15"):
        orders.atr(PLAIN, wide[:14], 14)


def test_a_3lgo_buy_rests_two_atrs_under_and_risks_half_a_percent_of_capital() -> None:
    close = Decimal("68.74")
    bars = [
        Bar(ON, close, close + Decimal("2.52"), close - Decimal("2.52"), close, 9)
    ] * 15  # ATR 5.04
    big = orders.Settings(capital=Decimal(234_000))
    got = orders.size(_buy(THREE_X), THREE_X, close, Decimal(1), big, {}, bars=bars)
    assert (got.stop, got.quantity) == (Decimal("58.66"), 116), "1,170 / 10.08 shares"
    zoo = orders.size(
        _buy(THREE_X), THREE_X, close, Decimal(1), big, {}, bars=bars, risk=Decimal("0.001")
    )
    assert zoo.quantity == 23, "the zoo's tenth of a percent: 234 / 10.08"
    up = orders.size(
        _buy(THREE_X), THREE_X, close, Decimal(1), big, {}, Decimal("75.61"), bars=bars
    )
    assert up.quantity == 69, "a gap up is risked at the dearer price: 1,170 / (75.61 - 58.66)"
    with pytest.raises(orders.Refused, match="emergency rule"):
        orders.size(_buy(THREE_X), THREE_X, close, Decimal(1), big, {}, Decimal(50), bars=bars)
    with pytest.raises(orders.Refused, match="needs 15"):
        orders.size(_buy(THREE_X), THREE_X, close, Decimal(1), big, {}, bars=bars[:14])
    flat = [Bar(ON, *(close,) * 4, 9)] * 15
    with pytest.raises(orders.Refused, match="nil or wider"):
        orders.size(_buy(THREE_X), THREE_X, close, Decimal(1), big, {}, bars=flat)
    with pytest.raises(orders.Refused, match="nil or wider"):
        orders.size(_buy(PLAIN), PLAIN, Decimal(5), Decimal(1), big, {}, bars=bars)


def test_the_cost_model_is_never_below_the_measured_paper_cost() -> None:
    """Canon B4: the paper ledger's slip at each fill's own moment (8 Dec, in DECISIONS; the 3 Dec
    figure was set against the day's close, whose move swamps it) is covered by the least any type
    of line is charged; a geared line, a UK share and a line read wide pay the dearer rate."""
    entries = DECISIONS.read_text("utf-8").split("\n## ")
    (text,) = [e for e in entries if "lane, money-slippage-at-the-fill)" in e.splitlines()[0]]
    got = re.search(r"all lines: measured (-?[\d.]+)% model ([\d.]+)%", text)
    assert got, "DECISIONS quotes no 'all lines' line of the ledger's report"
    now, measured = sum(orders_parts.assumed(PLAIN)) * 100, Decimal(got.group(1))
    assert now >= measured, f"the model charges {now}%, paper fills cost {measured}%"
    for quote in orders.QUOTED.values():  #: each line's dearest reading, and as much slipping
        assert sum(orders_parts.assumed(PLAIN)) >= 2 * quote
    dear = Decimal("0.0011")
    share, wide = replace(PLAIN, uk_tax=STAMP_DUTY), Line("MSTR", "US", "USD", 1)
    inverse = replace(PLAIN, stated=-1, cited=-1, source="its factsheet")
    for line, times in ((THREE_X, 3), (share, 1), (wide, 1), (inverse, 1)):
        assert orders_parts.assumed(line) == (dear * times, dear * times), line.symbol


#: What each line's paper fills lost to spread and slippage, % of value, and how many fills: read by
#: `python -m lab.slippage` on 24 Dec 2026, 239 fills; read again, a dearer figure raises its floor.
MEASURED = """3LGO 0.7289 3, 2MU -0.0298 10, SMGB 0.0611 14, IITU 0.0001 11, VHYG 0.0630 9,
5QQQ 0.5174 12, ISF 0.0247 13, VUSA -0.0016 7, SGLN 0.0449 16, VUAG -0.0301 3, EQQQ 0.0181 13,
IDTL 0.0508 12, AAPL 0.0467 14, TSLA 0.1684 18, NVDA -0.1586 23, SPCX -0.0543 17, MSTR 0.0889 16,
AMD 0.2395 7, MU -0.1197 20, IWDP 0.1028 1"""


def test_no_line_is_charged_under_its_measured_cost_nor_a_us_leg_under_the_floor() -> None:
    lines = {line.symbol: line for line in TRADED}
    rows = [row.split() for row in MEASURED.split(",")]
    assert len(rows) == 20 and sum(int(fills) for _, _, fills in rows) == 239
    under = [
        f"{symbol}: charged {charged}%, its fills cost {cost}%"
        for symbol, cost, _ in rows
        if (charged := sum(orders_parts.assumed(lines[symbol])) * 100) < Decimal(cost)
    ]
    assert not under, under
    for symbol, price in (("SPY", 690), ("AAPL", 270), ("DBC", 22), ("X", 5)):
        for leg in (orders.Leg.BUY, orders.Leg.SALE):
            line, value = Line(symbol, "US", "USD", 1), 100 * price * Decimal("0.8")
            paid = orders.charges(line, leg, 100, Decimal(price), Decimal("0.8")).total
            assert paid >= Decimal("0.002") * value, (symbol, leg, paid / value)


def test_the_fee_schedule_is_ibkr_uk_tiered_with_its_minimum_in_pounds() -> None:
    """His switch to IBKR Pro Tiered from Fri 4 Dec (R-MONEY-84): a London line pays 0.05%, at
    least 1 pound, or 1.70 dollars and at most 39 when quoted in dollars; and every London
    trade adds the LSE's exchange fee (0.0045%, at least 0.11 pounds) and 0.06 pounds clearing,
    pounds whatever the quote, so a dollar line's are its pounds at the day's rate."""
    assert "Tiered" in orders.BROKER
    pound, dollar = Decimal(1), Decimal("0.8")
    gbp, usd = PLAIN, Line("I", "LSE", "USD", 1)
    london = [
        orders.charges(gbp, orders.Leg.BUY, shares, Decimal(price), pound).commission
        for shares, price in ((1, "10.698"), (100, "10"), (10_000, "10"))
    ]
    assert london == [Decimal("1.17"), Decimal("1.17"), Decimal("54.56")], "1 + 0.11 + 0.06"
    small = orders.charges(usd, orders.Leg.BUY, 100, Decimal(10), dollar)
    assert small.commission == Decimal("1.53"), "1.70 dollars at 0.8 is 1.36, then 0.17 pounds"
    capped = orders.charges(usd, orders.Leg.SALE, 200_000, Decimal(1), dollar).commission
    assert capped == Decimal("31.2") + Decimal("7.2") + Decimal("0.06"), "39 dollars at most"
    assert small.currency == (Decimal(1000) + Decimal("1.70")) * dollar * Decimal(
        "0.0003"
    ) + Decimal("0.17") * Decimal("0.0003"), "the venue's pounds are paid in the dollars bought"


def _defined(module: object) -> set[str]:
    """The names a module's own source defines at its top: its functions, classes and numbers."""
    tree = ast.parse(Path(str(getattr(module, "__file__", ""))).read_text(encoding="utf-8"))
    assigned = (n.targets[0] for n in tree.body if isinstance(n, ast.Assign))
    named = {e.id for t in assigned for e in ast.walk(t) if isinstance(e, ast.Name)}
    return named | {n.name for n in tree.body if isinstance(n, ast.FunctionDef | ast.ClassDef)}


def test_sizing_and_stop_levels_each_live_in_their_own_module() -> None:
    sizing = {"HOLDINGS", "RISK", "LIQUIDITY", "TRADED_DAYS", "traded_value"}
    stops = {"STOP_FALL", "ZOO_ATRS", "ZOO_WINDOW", "Ranged", "stop_under", "atr", "zoo_level"}
    inner = {orders_size: {"room", "most", "risk_cap"}, orders_stop: {"stop_of"}}
    for module, names in ((orders_size, sizing), (orders_stop, stops)):
        assert names | inner[module] <= _defined(module), module.__name__
        assert not (names | inner[module]) & _defined(orders), "orders defines its parts' own"
        assert all(getattr(orders, n) is getattr(module, n) for n in names), "every caller as was"


def test_an_order_priced_at_dollars_per_pound_instead_of_pounds_per_dollar_is_refused_by_name() -> (
    None
):
    _order(DOLLAR, 1, "10", "0.79")
    with pytest.raises(ValueError, match="order o: USD at an exchange rate of 1.27"):
        _order(DOLLAR, 1, "10", "1.27")


def test_a_buy_under_settings_of_one_share_is_one_share_and_a_line_held_buys_no_more() -> None:
    """His 22 Dec ruling (root-blocker row 633): the five buy one share each until a judged
    strategy replaces them. Settings that name a share limit hold a buy to it, the shares held
    counted; settings that name none size by the room as before."""
    one = orders.Settings(capital=Decimal(10_000), shares=1)
    bought = orders.size(_buy(PLAIN), PLAIN, Decimal(1), Decimal(1), one, {})
    assert bought.quantity == 1, "a buy under settings of one share was sized by its room"
    with pytest.raises(orders.Refused, match="held"):
        orders.size(_buy(PLAIN), PLAIN, Decimal(1), Decimal(1), one, {"P": 1})
    roomy = orders.size(_buy(PLAIN), PLAIN, Decimal(1), Decimal(1), TEN_K, {})
    assert roomy.quantity > 1, "settings that name no share limit no longer size by the room"


def test_the_gate_refuses_a_fourth_buy_of_a_line_in_one_day() -> None:
    line = Line("P", "LSE", "GBP", 1)
    settings = orders.Settings(capital=Decimal(10_000))
    day = date(2025, 11, 14)
    two = tuple(Fill(f"e{n}", f"b{n}", "P", 1, Decimal(10), day) for n in range(2))
    three = (*two, Fill("e2", "b2", "P", 1, Decimal(10), day))
    order = orders.Order("b3", line, 1, Decimal(10), Decimal(1), Decimal("0.01"))
    orders.gate(order, settings, {"P": 2}, fills=two)
    with pytest.raises(orders.Refused, match="P.*3"):
        orders.gate(order, settings, {"P": 3}, fills=three)
    orders.gate(orders.Sale("s", line, 1), settings, {"P": 3}, fills=three)


def test_the_gate_refuses_a_five_times_buy_while_its_market_swings_fifteen_per_cent_a_year() -> (
    None
):
    settings = orders.Settings(capital=Decimal(10_000))
    five = Line("F5", "LSE", "GBP", 5)
    three = Line("F3", "LSE", "GBP", 3)
    wild = tuple(0.08 if n % 2 else -0.08 for n in range(20))
    calm = tuple(0.003 if n % 2 else -0.003 for n in range(20))
    buy5 = orders.Order("b5", five, 1, Decimal(10), Decimal(1), Decimal("0.01"))
    buy3 = orders.Order("b3", three, 1, Decimal(10), Decimal(1), Decimal("0.01"))
    with pytest.raises(orders.Refused, match="five-times"):
        orders.gate(buy5, settings, {}, moves={"F5": wild})
    orders.gate(buy3, settings, {}, moves={"F3": wild})
    orders.gate(buy5, settings, {}, moves={"F5": calm})
    orders.gate(orders.Sale("s", five, 1), settings, {"F5": 1}, moves={"F5": wild})


def test_a_buy_on_a_price_older_than_two_bars_is_refused_by_name_and_a_sale_is_told_never_stopped() -> (  # noqa: E501
    None
):
    five, stale = timedelta(minutes=5), timedelta(minutes=11)
    buy = replace(
        orders.Order("o", PLAIN, 10, Decimal(100), Decimal(1), Decimal(90)), market=Decimal(100)
    )
    with pytest.raises(orders.Refused, match=r"P.*11 min.*5 min"):
        orders.gate(buy, TEN_K, {}, price_age=stale, bar=five)
    for fresh in (timedelta(minutes=4), 2 * five):
        assert not orders.gate(buy, TEN_K, {}, price_age=fresh, bar=five)
    told = orders.gate(orders.Sale("s", PLAIN, 10), TEN_K, {"P": 10}, price_age=stale, bar=five)
    assert told and "P" in told and "11 min" in told
    assert not orders.gate(orders.Sale("s", PLAIN, 10), TEN_K, {"P": 10}, price_age=fresh, bar=five)
    assert not orders.gate(buy, TEN_K, {})


def test_a_five_times_line_holds_at_most_two_per_cent_of_the_capital_and_the_gate_says_so() -> None:
    settings = orders.Settings(capital=Decimal(10_000))
    five, three = Line("F5", "LSE", "GBP", 5), Line("F3", "LSE", "GBP", 3)
    assert orders_size.room(five, settings) == Decimal(200)
    assert orders_size.room(three, settings) == Decimal(10_000) / 5 / 3
    small = orders.Order("b5", five, 19, Decimal(10), Decimal(1), Decimal(9))
    orders.gate(small, settings, {})
    big = orders.Order("b5", five, 25, Decimal(10), Decimal(1), Decimal(9))
    with pytest.raises(orders.Refused, match="2%"):
        orders.gate(big, settings, {})
    more = orders.Order("b5", five, 10, Decimal(10), Decimal(1), Decimal(9))
    with pytest.raises(orders.Refused, match="2%"):
        orders.gate(more, settings, {"F5": 15})


def test_all_five_times_lines_together_hold_at_most_five_per_cent_of_the_capital() -> None:
    settings = orders.Settings(capital=Decimal(10_000))
    five, three = Line("F5", "LSE", "GBP", 5), Line("F3", "LSE", "GBP", 3)
    held = Decimal(350)  #: pounds the book's five-times holdings cost already

    def buy(line: Line, shares: int) -> orders.Order:
        return orders.Order("b", line, shares, Decimal(10), Decimal(1), Decimal("0.01"))

    assert not orders.gate(buy(five, 14), settings, {}, five_times=held)
    with pytest.raises(orders.Refused, match=r"5%"):
        orders.gate(buy(five, 16), settings, {}, five_times=held)
    assert not orders.gate(buy(three, 16), settings, {}, five_times=held)
    assert not orders.gate(orders.Sale("s", five, 1), settings, {"F5": 1}, five_times=held)
    assert not orders.gate(buy(five, 16), settings, {})


def test_a_five_times_buy_with_under_twenty_market_moves_is_refused_by_name_never_passed_or_crashed() -> (  # noqa: E501
    None
):
    settings = orders.Settings(capital=Decimal(10_000))
    five = Line("F5", "LSE", "GBP", 5)
    three = Line("F3", "LSE", "GBP", 3)
    calm = tuple(0.003 if n % 2 else -0.003 for n in range(20))
    buy5 = orders.Order("b5", five, 1, Decimal(10), Decimal(1), Decimal("0.01"))
    buy3 = orders.Order("b3", three, 1, Decimal(10), Decimal(1), Decimal("0.01"))
    short: tuple[dict[str, tuple[float, ...]], ...] = ({}, {"F5": ()}, {"F5": calm[:5]})
    for moves in short:
        with pytest.raises(orders.Refused, match=r"b5.*F5.*swing"):
            orders.gate(buy5, settings, {}, moves=moves)
    assert not orders.gate(buy5, settings, {}, moves={"F5": calm})
    assert not orders.gate(buy3, settings, {}, moves={})


def test_a_buy_that_takes_the_cost_of_everything_held_past_the_capital_is_refused(
    tmp_path: Path,
) -> None:
    """Cost held or working on all three sides counts to the desk's one pot; sales still go."""
    from desk import book, day_send
    from desk.broker import Pretend
    from desk.command import CAPITAL

    lines = [Line(s, "LSE", "GBP", 1) for s in "ABCD"]
    a, b, c, d = lines
    bar = Bar(ON, *(Decimal(100),) * 4, 10**8)
    broker = Pretend({line: (bar,) for line in lines}, {}, lagging={"C"})
    book.record_rates(tmp_path, ON, {"GBP": Decimal(1)})
    broker.open(ON)
    roomy = orders.Settings(capital=Decimal(10_000_000))  #: the side's own: never the pot

    def go(made: orders.Order | orders.Sale) -> book.Sent:
        kept = book.intend(tmp_path, made.order_id, ("rule", made.line.symbol, ON), bar)
        sent = day_send._send(tmp_path, broker, made, roomy, None, None)
        book.chain(tmp_path, kept, day_send._answer(tmp_path, ON, sent))
        return sent

    def buy(name: str, line: Line, shares: int) -> book.Sent:
        price, stop = Decimal(100), Decimal(90)
        return go(orders.Order(name, line, shares, price, Decimal(1), stop, session=ON))

    part = int(CAPITAL // 100) // 3  #: whole shares at 100 pounds: a third of the pot
    assert buy("20251114-rule-A", a, part).filled == part
    assert buy("20251114-zoo_x-B", b, part).filled == part
    working = int(CAPITAL // 100) - 2 * part - 20  #: 2,000 pounds of the pot left free
    assert buy("20251114-inc_x-C", c, working).filled == 0, "it works at the broker"
    assert buy("20251114-rule-D", d, 1).filled == 1, "a buy inside the pot still goes"
    past = buy("20251114-more-D", d, 30)
    assert past.filled == 0, "3,000 pounds more would take the cost held past the pot"
    assert past.order_id in (past.reason or ""), "refused by name"
    assert go(orders.Sale("20251114-rule-A-out", a, part, ON)).filled == part, "sales go"


@pytest.mark.parametrize(
    ("sold_at", "rated", "live", "fits", "refused"),
    [
        (None, True, None, 4, 5),  #: 500 of the pot's 1,000 pounds held, and the buy's own costs
        (None, True, 150, 3, 4),  #: counted at the live price, the dearer
        (None, True, 95, 4, 5),  #: a live price under the close never lowers it
        (60, True, None, 7, 8),  #: 200 pounds lost, and the trip's costs
        (160, True, None, 12, 13),  #: 300 pounds gained, less the trip's costs
        (60, False, None, None, 1),  #: a sale with no rate kept: its loss is not known, never none
        (60, None, None, 7, 8),  #: the line sold has left the master: its loss still counts
        (160, None, None, 9, 10),  #: and its gain, its costs not known, never does
    ],
)
def test_the_pot_counts_what_is_held_and_booked_and_never_guesses(
    tmp_path: Path,
    sold_at: int | None,
    rated: bool | None,
    live: int | None,
    fits: int | None,
    refused: int,
) -> None:
    """One buy of 5 at 100 pounds behind a pot of 1,000: held, or sold at a loss or a gain."""
    from desk import book, book_parts2
    from desk.broker import Pretend

    line = PLAIN if rated is not None else Line("GONE", "LSE", "GBP", 1)
    if rated is not False:
        book.record_rates(tmp_path, ON, {"GBP": Decimal(1)})
    first = orders.Order("20251114-rule-P", line, 5, Decimal(100), Decimal(1), Decimal(90))
    book_parts2.rest(tmp_path, first)
    book._record(tmp_path, [Fill("1", first.order_id, line.symbol, 5, Decimal(100), ON)])
    if sold_at:
        sale = Fill("2", "20251114-rule-P-out", line.symbol, -5, Decimal(sold_at), ON)
        book._record(tmp_path, [sale])
    room, market = replace(TEN_K, pot=Decimal(1_000)), None if live is None else Decimal(live)

    def ask(shares: int) -> None:
        order = orders.Order(
            "20251114-more-P", PLAIN, shares, Decimal(100), Decimal(1), Decimal(90), market=market
        )
        book._within_pot(tmp_path, Pretend({PLAIN: ()}, {}), order, room)

    if fits:
        ask(fits)
    with pytest.raises(orders.Refused, match="20251114-more-P: .* pot"):
        ask(refused)


@pytest.mark.parametrize(
    ("word", "told", "left"),
    [("3 shares still to be done", 5, 3), ("Cancelled", 5, 0), ("Cancelled", 6, 1), (None, 8, 3)],
)
def test_a_part_filled_buy_counts_only_the_shares_the_ledger_lacks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, word: str | None, told: int, left: int
) -> None:
    """A buy of 8 with 5 in the ledger: those still to come, or filled since it was read."""
    from desk import book, book_parts2
    from desk.broker import Pretend, Report

    order = orders.Order("20251114-inc_x-P", PLAIN, 8, Decimal(100), Decimal(1), Decimal(90))
    book_parts2.keep_size(tmp_path, order)
    fill = Fill("1", order.order_id, "P", 5, Decimal(100), ON)
    book._record(tmp_path, [fill])
    broker = Pretend({PLAIN: ()}, {})
    said = Report(order.order_id, (replace(fill, quantity=told),), word)
    monkeypatch.setattr(broker, "report", lambda _: said)
    whole = orders.pennies(orders.cost(order))
    assert book.working(tmp_path, broker, ON) == (
        {order.order_id: whole * left / 8} if left else {}
    )
    assert book.working(tmp_path, broker, ON + timedelta(days=15)) == {}, "too old to ask after"


@pytest.mark.parametrize("line", [PLAIN, Line("GONE", "LSE", "GBP", 1)])  #: the order's, unlisted
def test_the_pot_counts_the_costs_paid_on_a_buy_still_held(tmp_path: Path, line: Line) -> None:
    """The commission a held buy paid is spent: a pot that holds the next buy only by leaving it
    out refuses it, and one with room for both buys' whole costs lets it go."""
    from desk import book, book_parts2
    from desk.broker import Pretend

    first = orders.Order("20251114-rule-X", line, 5, Decimal(100), Decimal(1), Decimal(90))
    after = replace(first, order_id="20251114-more-P", line=PLAIN, quantity=4)
    book_parts2.rest(tmp_path, first)
    book_parts2.keep_size(tmp_path, first)
    book._record(tmp_path, [Fill("1", first.order_id, line.symbol, 5, Decimal(100), ON)])
    broker, both = Pretend({PLAIN: ()}, {}), orders.cost(first) + orders.cost(after)
    penny = Decimal("0.01")
    book._within_pot(tmp_path, broker, after, replace(TEN_K, pot=both + penny))
    with pytest.raises(orders.Refused, match="20251114-more-P: .* pot"):
        book._within_pot(tmp_path, broker, after, replace(TEN_K, pot=both - penny))


def test_an_order_can_be_marked_to_fill_at_the_close_and_never_with_a_limit() -> None:
    """A buy fills at once unless marked for the close, and a close order takes no limit."""
    plain = _order(PLAIN, 1, "10")
    close = replace(plain, order_id="b3", at_close=True)
    assert (plain.at_close, close.at_close) == (False, True)
    with pytest.raises(ValueError, match="b3 on P: limit 10, but .* close takes no limit"):
        replace(close, limit=Decimal(10))


def test_on_paper_the_desk_holds_twenty_lines_and_ten_trials_each_line_still_a_fifth() -> None:
    from desk import incubation

    paper = orders.Settings(Decimal(10_000))
    assert (paper.lines, incubation.MOST_OPEN, orders.REAL_MONEY_LINES) == (20, 10, 5)
    assert (paper.holdings, paper.open_risk, paper.new_lines) == (5, Decimal("0.03"), 4)


def test_the_desk_as_built_holds_twenty_lines_at_the_paper_door_and_five_at_any_other(
    tmp_path: Path,
) -> None:
    from desk import command, paper

    class Elsewhere(paper.Door):
        """A door that is not the desk's paper one, as real money's would be."""

    ours = command._desk(tmp_path, lambda _text: 1, tmp_path)  #: the desk the runner trades with
    real = replace(ours, door=Elsewhere(paper.DESK))
    small = replace(real, room=replace(real.room, lines=3))
    for desk, most in ((ours, 20), (real, 5), (small, 3)):
        held = {f"S{n}": 1 for n in range(most)}
        orders.gate(_order(PLAIN, 1, "1"), desk.room, dict(list(held.items())[1:]))
        with pytest.raises(orders.Refused, match=f"{most} holdings already, at most {most}$"):
            orders.gate(_order(PLAIN, 1, "1"), desk.room, held)
        assert replace(desk.room, lines=20) == ours.room  # the count of lines alone differs
