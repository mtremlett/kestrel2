"""Contract tests for desk.t212_track: his Trading 212 export read into holdings, each holding's
agreed stop, R and take-profit ladder, and the shares to sell to hold a set risk (his 20 Dec)."""

from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import date, timedelta
from decimal import Decimal

import pytest

from desk.lines import Line
from desk.store import Bar
from desk.t212 import Client, Side
from desk.t212_track import Holding, fills, holdings, live, plan, plans, state, told

ISIN, OTHER = "IE00BK5BR626", "IE00B4ND3602"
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
    """n daily bars closing at 100, each 1 either side (an ATR of 2), planted lows and highs."""
    start, lows, highs = date(2026, 10, 1), lows or {}, highs or {}
    return [
        Bar(
            start + timedelta(i),
            Decimal(100),
            Decimal(highs.get(i, "101")),
            Decimal(lows.get(i, "99")),
            Decimal(100),
            1000,
        )
        for i in range(n)
    ]


def test_his_export_becomes_holdings_at_their_pounds_cost_and_a_sale_lowers_or_ends_one() -> None:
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
    assert [f.shares for f in got][:2] == [Decimal(30), Decimal(10)]
    assert got[0].price == Decimal(100)  # pence to pounds
    (one,) = holdings(got)
    assert (one.isin, one.shares, one.since) == (ISIN, Decimal(25), date(2026, 12, 18))
    assert one.cost == Decimal(101)  # 30 at 100 and 10 at 104; the sale keeps the cost


def test_a_sale_of_more_than_is_held_and_a_foreign_unit_are_refused_by_name() -> None:
    oversold = HEAD + _row("Market buy", "2026-12-18 16:00:00", ISIN, "1", "5", "GBP")
    oversold += _row("Market sell", "2026-12-18 17:00:00", ISIN, "2", "5", "GBP")
    with pytest.raises(ValueError, match="TK: sold 2"):
        holdings(fills(iter(oversold.splitlines(keepends=True))))
    with pytest.raises(ValueError, match="'EUR' is not read"):
        fills(iter([HEAD, _row("Market buy", "2026-12-18 16:00:00", ISIN, "1", "5", "EUR")]))


def test_the_stop_sits_a_fifth_of_an_atr_under_the_last_swing_low_never_within_two_atr() -> None:
    far = _bars(lows={20: "90"})  # a swing low 5 ATR under the close, older than the ATR's window
    held = Holding(ISIN, "TK", Decimal(10), Decimal(100), far[-1].day, "GBP")
    assert plan(LINE, held, far).stop == Decimal("89.6")
    near = _bars(lows={20: "98.5"})  # within 2 ATR: an ordinary day takes it, so 2 ATR it is
    assert plan(LINE, held, near).stop == Decimal(96)
    assert plan(LINE, held, _bars()).stop == Decimal(96)  # no swing low at all


def test_each_take_profit_reached_lifts_the_stop_a_rung_and_the_sale_holds_the_risk() -> None:
    seen = _bars(lows={20: "90"})
    held = Holding(ISIN, "TK", Decimal(100), Decimal(100), seen[-1].day, "GBP")
    first = plan(LINE, held, seen)  # R = 100 - 89.6 = 10.4
    assert (first.r, first.tps, first.reached) == (
        Decimal("10.4"),
        (Decimal("110.4"), Decimal("120.8"), Decimal("131.2")),
        0,
    )
    assert first.risk == Decimal(1040)
    assert first.sell == Decimal(100) - Decimal(1000) / Decimal("10.4")
    after = [
        Bar(seen[-1].day + timedelta(d), Decimal(100), Decimal(h), Decimal(99), Decimal(102), 1)
        for d, h in ((1, "111"), (2, "101"))
    ]
    tp1 = plan(LINE, held, [*seen, *after])
    assert (tp1.reached, tp1.stop, tp1.risk, tp1.sell) == (1, Decimal(100), Decimal(0), Decimal(0))
    tp2 = plan(LINE, held, [*seen, after[0], replace_high(after[1], "121")])
    assert (tp2.reached, tp2.stop) == (2, Decimal("110.4"))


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
    text = told(made)
    assert "STOP £96.00" in text and "NOT PLANNED  BA" in text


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
    assert "SELL ALL 10.0000 sh: TP3 reached" in told([p])
    fallen = _bars(highs={35: "105"}) + [
        Bar(date(2026, 11, 10), Decimal(99), Decimal(99), Decimal(97), Decimal(97), 1000)
    ]
    q = plan(LINE, held, fallen)
    assert not isinstance(q, str) and q.reached == 1 and q.stop >= q.last.close
    assert q.sell == 10 and "SELL ALL 10.0000 sh: its stop" in told([q])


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


def test_his_live_holdings_read_in_the_stores_units_and_each_price_told_against_its_plan() -> None:
    env = {f"TRADING212_LIVE_API_{part}": "fake" for part in ("KEY", "SECRET")}
    (held,), now = live(Client(Side.LIVE, env, _wire))
    assert (held.ticker, held.shares, held.cost, held.since) == (
        "TST",
        Decimal(100),
        Decimal(100),
        date(2026, 11, 9),
    )
    assert now == {ISIN: Decimal("89.5")}
    made = plans([held], {ISIN: LINE}, lambda _: _bars(lows={20: "90"}))
    assert "NOW 8,950.00p: AT OR UNDER ITS STOP: sell" in told(made, now)
    p = made[0]
    assert not isinstance(p, str)
    assert state(p, Decimal(100)) == "between its stop and TP1"
    assert state(p, Decimal(121)) == "AT TP2: sell two thirds, lift the stop"


def test_the_price_now_says_sell_all_at_tp3_and_never_again_a_third_already_taken() -> None:
    held = Holding(ISIN, "TST", Decimal(10), Decimal(100), date(2026, 10, 30), "GBP")
    p = plan(LINE, held, _bars())
    assert not isinstance(p, str) and p.reached == 0
    assert state(p, p.tps[2]) == "AT TP3: sell all"
    assert state(p, p.tps[0]) == "AT TP1: sell a third, lift the stop"
    taken = plan(LINE, held, _bars(highs={35: str(p.tps[0])}) + [_bars()[-1]])
    assert not isinstance(taken, str) and taken.reached == 1
    assert state(taken, taken.tps[0]) == "TP1 taken: hold to TP2"


def test_after_tp3_is_taken_the_price_now_still_says_sell_all() -> None:
    held = Holding(ISIN, "TST", Decimal(10), Decimal(100), date(2026, 10, 30), "GBP")
    p = plan(LINE, held, _bars(highs={35: "130"}))
    assert not isinstance(p, str) and p.reached == 3
    assert state(p, p.tps[2] - 1) == "AT TP3: sell all"
