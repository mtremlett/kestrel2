"""Contract tests for desk.t212_track: his Trading 212 export read into holdings, each holding's
agreed stop, R and take-profit ladder, and the shares to sell to hold a set risk (his 20 Dec)."""

from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import date, timedelta
from decimal import Decimal

import pytest

from desk.lines import Line
from desk.orders_stop import atr
from desk.store import Bar
from desk.t212 import Client, Side
from desk.t212_track import Holding, fills, live, plan, plans, stop_for

ISIN, OTHER = "GB00BH4HKS39", "US0378331005"
LINE = Line("TST", "LSE", "GBP", 1, isin=ISIN)
HEAD = (
    "Action\tTime (UTC)\tISIN\tTicker\tName\tID\tNo. of shares\tPrice / share\t"
    "Currency (Price / share)\tExchange rate\tResult\tCurrency (Result)\tTotal\tCurrency (Total)\n"
)


def _row(action: str, when: str, isin: str, shares: str, price: str, unit: str) -> str:
    cells = [action, when, isin, "TK", "Name", f"id{when[-8:]}", shares, price, unit, "1"]
    return "\t".join([*cells, "", "", "0", "GBP"]) + "\n"


def _bars(
    n: int = 40, lows: dict[int, str] | None = None, highs: dict[int, str] | None = None
) -> list[Bar]:
    """n daily bars closing at 100, a range of 4 (an ATR of 4), planted lows and highs."""
    start, lows, highs = date(2026, 10, 1), lows or {}, highs or {}
    return [
        Bar(
            start + timedelta(i),
            Decimal(100),
            Decimal(highs.get(i, "100")),
            Decimal(lows.get(i, "96")),
            Decimal(100),
            1000,
        )
        for i in range(n)
    ]


def test_his_export_is_read_as_buys_and_sales_at_their_pounds_price() -> None:
    text = HEAD + "".join(
        [
            _row("Deposit", "2026-12-18 09:00:00+00:00", "", "", "", "GBP"),
            _row("Market buy", "2026-12-18 16:11:51+00:00", ISIN, "30", "10000", "GBX"),
            _row("Market buy", "2026-12-18 16:11:52+00:00", ISIN, "10", "10400", "GBX"),
            _row("Market sell", "2026-12-19 10:00:00+00:00", ISIN, "15", "10500", "GBX"),
            _row("Market buy", "2026-12-18 16:15:00", OTHER, "4", "79.99", "GBP"),
            _row("Stop sell", "2026-12-19 11:00:00", OTHER, "3.9999999999", "78", "GBP"),
        ]
    )
    got = fills(iter(text.splitlines(keepends=True)))
    sold = [Decimal(-15), Decimal("-3.9999999999")]
    assert [f.shares for f in got] == [30, 10, 4, *sold]
    assert got[0].price == Decimal(100)  # pence to pounds


def test_his_stop_is_the_nearer_of_two_ranges_under_the_high_close_and_the_five_day_low() -> None:
    fund = Line("5SPY", "LSE", "GBP", 1, isin="IE00BYZTVT56")
    start = date(2026, 11, 2)
    for tail, nearer in (
        ([266, 270, 268, 265, 264], "low"),
        ([262, 263, 264, 266, 270, 269], "range"),
    ):
        closes = [260] * 30 + tail
        seen = [
            Bar(start + timedelta(i), Decimal(c), Decimal(c + 2), Decimal(c - 2), Decimal(c), 1000)
            for i, c in enumerate(closes)
        ]
        under_high = max(b.close for b in seen[-5:]) - 2 * atr(fund, seen, 14)
        five_day_low = min(b.low for b in seen[-5:])
        assert (five_day_low > under_high) == (nearer == "low"), tail
        stop, _ = stop_for(fund, seen)
        assert stop == max(under_high, five_day_low), (tail, stop, under_high, five_day_low)


def test_each_take_profit_reached_lifts_the_stop_a_rung_and_the_sale_holds_the_risk() -> None:
    seen = _bars(lows={39: "92"})
    held = Holding(ISIN, "TK", Decimal(200), Decimal(100), seen[-1].day, "GBP")
    first = plan(LINE, held, seen)  # R = 100 - 92 = 8
    assert (first.r, first.tps, first.reached) == (
        Decimal(8),
        (Decimal(108), Decimal(116), Decimal(124)),
        0,
    )
    assert first.risk == Decimal(1600)
    assert first.sell == Decimal(200) - Decimal(1000) / 8
    after = [
        Bar(seen[-1].day + timedelta(d), Decimal(100), Decimal(h), Decimal(99), Decimal(102), 1)
        for d, h in ((1, "111"), (2, "101"))
    ]
    tp1 = plan(LINE, held, [*seen, *after])
    assert (tp1.reached, tp1.stop, tp1.risk, tp1.sell) == (1, Decimal(100), Decimal(0), Decimal(0))
    tp2 = plan(LINE, held, [*seen, after[0], replace_high(after[1], "121")])
    assert (tp2.reached, tp2.stop) == (2, Decimal(108))


def replace_high(bar: Bar, high: str) -> Bar:
    return Bar(bar.day, bar.open, Decimal(high), bar.low, bar.close, bar.volume)


def test_a_holding_with_no_line_or_a_buy_in_another_unit_is_named_and_the_rest_are_planned() -> (
    None
):
    seen = _bars()
    day = seen[-1].day
    good = Holding(ISIN, "TK", Decimal(1), Decimal(100), day, "GBP")
    pence = Holding(ISIN, "PN", Decimal(1), Decimal(10000), day, "GBP")  # 100x off its close
    stray = Holding("GB0002634946", "BA", Decimal(1), Decimal(5), day, "GBX")
    made = plans([good, pence, stray], {ISIN: LINE}, lambda _: seen)
    assert made[0] != made[1] and not isinstance(made[0], str)
    assert made[1] == f"PN: bought at 10000, no bar near it on {day}"
    assert made[2] == "BA (GB0002634946): not a line the desk keeps prices for"
    assert not isinstance(made[0], str) and made[0].stop == 96


def test_a_dollar_holding_is_refused_since_the_risk_is_in_pounds_and_nothing_converts() -> None:
    text = HEAD + _row("Market buy", "2026-12-18 16:11:51+00:00", ISIN, "3", "100", "USD")
    with pytest.raises(ValueError, match="'USD' is not read"):
        fills(iter(text.splitlines(keepends=True)))


def test_a_buy_at_or_under_its_first_stop_is_refused_by_name_never_planned() -> None:
    held = Holding(ISIN, "TST", Decimal(10), Decimal(95), date(2026, 11, 9), "GBP")
    with pytest.raises(ValueError, match="at or under its first stop"):
        plan(LINE, held, _bars())


def test_tp3_reached_or_a_stop_above_the_close_sells_every_share_and_says_so() -> None:
    held = Holding(ISIN, "TST", Decimal(10), Decimal(100), date(2026, 10, 30), "GBP")
    rally = _bars(highs={35: "130"})
    p = plan(LINE, held, rally)
    assert not isinstance(p, str) and p.reached == 3 and p.sell == 10
    fallen = _bars(highs={35: "105"}) + [
        Bar(date(2026, 11, 10), Decimal(99), Decimal(99), Decimal(97), Decimal(97), 1000)
    ]
    q = plan(LINE, held, fallen)
    assert not isinstance(q, str) and q.reached == 1 and q.stop >= q.last.close
    assert q.sell == 10


LIVE = {
    "/equity/metadata/instruments": [{"ticker": "TSTl_EQ", "isin": ISIN, "currencyCode": "GBX"}],
    "/equity/portfolio": [
        {
            "ticker": "TSTl_EQ",
            "quantity": 100,
            "averagePrice": 10000,
            "currentPrice": 8950,
            "initialFillDate": "2026-11-09T16:11:51.000+00:00",
        }
    ],
}


def _wire(address: str, _headers: Mapping[str, str]) -> bytes:
    return json.dumps(LIVE[address.removeprefix(Side.LIVE.value)]).encode()


def test_his_live_holdings_and_their_prices_are_read_in_the_stores_units() -> None:
    env = {f"TRADING212_LIVE_API_{part}": "fake" for part in ("KEY", "SECRET")}
    (held,), now = live(Client(Side.LIVE, env, _wire))
    assert (held.ticker, held.shares, held.cost, held.since) == (
        "TST",
        Decimal(100),
        Decimal(100),
        date(2026, 11, 9),
    )
    assert now == {ISIN: Decimal("89.5")}
