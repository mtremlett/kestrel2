"""simcity_fills: the desk's real buys decided again from the bars before them come out the same;
a recorded size, stop or signal that differs fails naming the fill and the field."""

from __future__ import annotations

import sys
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from functools import partial
from pathlib import Path

import pytest

from desk import bars, book, command, day, intraday, keeper, orders, restop, simcity_fills, venues
from desk.broker import Fill, Pretend
from desk.lines import YARDSTICK
from desk.orders import Settings, stop_under, zoo_level
from desk.rollup import Candle
from desk.simcity_fills import SCHEDULES, Mismatch, Rules, replay

sys.path.insert(0, str(Path(__file__).parents[1] / "scenes"))  #: the scenes' rehearsal data
from rehearsal import CLEAN as SCENE  # noqa: E402  the path above comes first
from rehearsal import LINES, SESSIONS

CLEAN = {**SCENE, YARDSTICK: SCENE[LINES[1]]}  #: the yardstick among its lines, as the scenes'
ROOM, RATES = Settings(Decimal(10_000)), {"GBP": Decimal(1), "USD": Decimal("0.79")}
STORE = partial(intraday.session, Path("no-store"))  #: the daily fills read no five-minute bar


@pytest.fixture(scope="module")
def lived(
    tmp_path_factory: pytest.TempPathFactory,
) -> tuple[tuple[Fill, ...], dict[str, Decimal]]:
    """The scenes' months lived at the pretend broker: the desk's own ledger and stop levels."""
    return _lived(tmp_path_factory.mktemp("desk"))


def _lived(root: Path) -> tuple[tuple[Fill, ...], dict[str, Decimal]]:
    """The months lived in the folder given, under whatever fees the orders read."""
    pretend, began = Pretend(CLEAN, {}), CLEAN_FIRST
    for on in (s for s in SESSIONS if s > began):
        pretend.open(on)
        saved = {
            x: [b for b in bars if b.day <= on] for x, bars in CLEAN.items() if bars[0].day < on
        }
        day.run(root, saved, pretend, ROOM, on, RATES, True)
    return book.fills(root), book.levels(root)


CLEAN_FIRST: date = min(bars[0].day for bars in CLEAN.values())


def test_an_honest_ledger_replays_the_same_and_a_planted_difference_names_fill_and_field(
    lived: tuple[tuple[Fill, ...], dict[str, Decimal]],
) -> None:
    fills, stops = lived
    buys = [i for i, f in enumerate(fills) if f.quantity > 0]
    assert buys and replay(STORE, CLEAN, fills, stops, ROOM, RATES) == ()
    i = buys[0]
    size = [*fills[:i], replace(fills[i], quantity=fills[i].quantity + 1), *fills[i + 1 :]]
    first = fills[i].execution_id, "size", str(fills[i].quantity + 1), str(fills[i].quantity)
    assert replay(STORE, CLEAN, size, stops, ROOM, RATES)[0] == Mismatch(*first)
    oid = fills[i].order_id  #: its stop since raised (the thirds, the trail): kept as never raised
    plain = {k: v for k, v in stops.items() if k.rpartition("-")[0] != oid}
    plain[f"{oid}-stop"] = fills[i].price - stops[f"{oid}-risk"]
    assert replay(STORE, CLEAN, fills, plain, ROOM, RATES) == ()
    (wrong,) = replay(
        STORE, CLEAN, fills, {**plain, f"{oid}-stop": plain[f"{oid}-stop"] - 1}, ROOM, RATES
    )
    assert (wrong.fill, wrong.field) == (fills[i].execution_id, "stop")
    assert fills[i].execution_id in wrong.words()
    day_, _, line = fills[i].order_id.split("-", 2)
    zoo = [*fills[:i], replace(fills[i], order_id=f"{day_}-zoo-{line}"), *fills[i + 1 :]]
    (unruled,) = replay(STORE, CLEAN, zoo, {}, ROOM, RATES)
    assert (unruled.fill, unruled.field) == (fills[i].execution_id, "rule")


def test_a_buy_made_before_the_capital_changed_replays_under_the_capital_and_pound_rate_of_its_day(
    lived: tuple[tuple[Fill, ...], dict[str, Decimal]],
) -> None:
    """RB-273's sizes: ten honest buys made under the 10,000 capital were told wrong in size,
    replayed under today's 234,000 and today's pound. A buy one share out is still named."""
    fills, stops = lived
    today = Settings(Decimal(234_000)), {"GBP": Decimal(1), "USD": Decimal("0.70")}
    kept = {(s, c): r for s in SESSIONS for c, r in RATES.items()}  #: each day's pound, as kept
    capitals = {CLEAN_FIRST: ROOM.capital}  #: the capital from each day on, as he ruled it
    assert replay(STORE, CLEAN, fills, stops, *today, capitals=capitals, kept=kept) == ()
    i = next(i for i, f in enumerate(fills) if f.quantity > 0)
    planted = [*fills[:i], replace(fills[i], quantity=fills[i].quantity + 1), *fills[i + 1 :]]
    found = replay(STORE, CLEAN, planted, stops, *today, capitals=capitals, kept=kept)
    named = fills[i].execution_id, "size", str(fills[i].quantity + 1), str(fills[i].quantity)
    assert found[:1] == (Mismatch(*named),)


def test_a_buy_sized_under_an_earlier_fee_schedule_replays_under_the_fees_of_its_day(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Root-blocker row 273's last sizes, measured 20 Dec on a43f9ebd: IB1T 385 (16 Nov) was sized
    under London's 3-pound minimum, before 5 Dec's IBKR UK Tiered of 1 pound, and replays as 386
    under today's fees. A buy is sized again under the fee schedule of its own day; one a share
    out is still named."""
    today = dict(orders.FEES)
    dearer = {k: replace(f, minimum=f.minimum + 40) for k, f in today.items()}
    monkeypatch.setattr(orders, "FEES", dearer)
    fills, stops = _lived(tmp_path / command.ROOT)
    monkeypatch.setattr(orders, "FEES", today)
    told = replay(STORE, CLEAN, fills, stops, ROOM, RATES)
    assert any(m.field == "size" for m in told)  #: under today's fees, the old buys read wrong
    assert replay(STORE, CLEAN, fills, stops, ROOM, RATES, fees={CLEAN_FIRST: dearer}) == ()
    i = next(i for i, f in enumerate(fills) if f.quantity > 0)
    planted = [*fills[:i], replace(fills[i], quantity=fills[i].quantity + 1), *fills[i + 1 :]]
    found = replay(STORE, CLEAN, planted, stops, ROOM, RATES, fees={CLEAN_FIRST: dearer})
    named = fills[i].execution_id, "size", str(fills[i].quantity + 1), str(fills[i].quantity)
    assert found[:1] == (Mismatch(*named),)
    #: the command's own table: London's least is 3 until 4 Dec, today's schedule from the 5th
    (first, fixed), (since, tiered) = sorted(SCHEDULES.items(), key=lambda dated: dated[0])
    assert (first, since) == (date.min, date(2026, 12, 5)) and tiered == today
    assert {fixed["LSE", money].minimum for money in RATES} == {Decimal(3)}
    #: and the command itself replays the ledger by its table: with these months' fees in it, clean
    monkeypatch.setattr(keeper, "saved", lambda *_: (CLEAN, ()))
    monkeypatch.setattr(command, "rates", lambda *_: RATES)
    monkeypatch.setattr(simcity_fills, "STOP_RULES", Rules())
    monkeypatch.setattr(simcity_fills, "SCHEDULES", {date.min: dearer})
    assert simcity_fills.main({"KESTREL2_DATA": str(tmp_path)}) == 0


def test_a_stop_raised_after_the_buy_replays_as_the_stop_it_was_bought_with(
    lived: tuple[tuple[Fill, ...], dict[str, Decimal]],
) -> None:
    """money-take-profit-thirds: a stop the day raised since (to the trail or the buy price,
    marked `<id>-trail`: every buy of these months, money-thirds-backtest) is judged by the first
    one, the fill less its R (`<id>-risk`); a raised stop with no R kept is named, never passed."""
    fills, raised = lived
    i, oid = next((i, f.order_id) for i, f in enumerate(fills) if f.quantity > 0)
    assert f"{oid}-trail" in raised and replay(STORE, CLEAN, fills, raised, ROOM, RATES) == ()
    wrong = {**raised, f"{oid}-risk": raised[f"{oid}-risk"] + 1}
    (low,) = replay(STORE, CLEAN, fills, wrong, ROOM, RATES)
    assert (low.fill, low.field) == (fills[i].execution_id, "stop")
    unmeasured = {k: v for k, v in raised.items() if k != f"{oid}-risk"}
    (lost,) = replay(STORE, CLEAN, fills, unmeasured, ROOM, RATES)
    assert (lost.field, lost.recorded) == ("stop", "raised, its first stop not kept")


def test_an_intraday_zoo_fill_replays_from_its_own_five_minute_bars_before_its_moment(
    tmp_path: Path,
) -> None:
    """money-replay-intraday-fills: a 5m zoo buy is decided again by intraday.today from its line's
    session in the one store up to the bar its id names (later bars unseen), one share, its stop
    the zoo's; a bar it did not buy on, a missing bar or a moved stop is named, never skipped."""
    line, on, store = intraday.zoo_lines()[0], date(2026, 11, 17), tmp_path / "bars.db"
    start, n = venues.hours("LSE", on).open, [Decimal(100) + Decimal(k) / 5 for k in range(30)]
    fives = [
        bars.Five(start + timedelta(minutes=5 * k), c, c, c - 1, c, 1) for k, c in enumerate(n)
    ]
    with bars.writing(store) as round_:
        round_.five(line, fives)
    seen = [Candle(b.start, b.open, b.high, b.low, b.close, 1, "") for b in fives[:21]]
    oid = f"20261117-zoo_micro_pullback_5m-{line.symbol}-0940B"  #: bought on the 21st bar
    buy, level = Fill("e1", oid, line.symbol, 1, n[20], on), zoo_level(line, n[20], seen)
    stops, five = {f"{oid}-stop": level}, partial(intraday.session, store)
    assert replay(five, {}, [buy], stops, ROOM, RATES) == ()
    held = replace(buy, order_id=f"{oid}-r1", execution_id="e2")
    (late,) = replay(five, {}, [buy, held], {}, ROOM, RATES)  #: held: the rule's step HOLDs
    assert (late.fill, late.field, late.replayed) == ("e2", "signal", "HOLD")
    early = replace(buy, order_id=oid.replace("0940", "0935"))
    assert replay(five, {}, [early], {}, ROOM, RATES)[0].field == "signal"
    gone = replace(buy, order_id=oid.replace("0940", "1700"))
    assert replay(five, {}, [gone], {}, ROOM, RATES)[0].field == "rule"
    moved = replay(five, {}, [buy], {f"{oid}-stop": level - 1}, ROOM, RATES)
    assert [(m.field, m.recorded) for m in moved] == [("stop", str(level - 1))]
    assert replay(five, {}, [replace(buy, quantity=2)], stops, ROOM, RATES)[0].field == "size"


def test_a_zoo_fill_whose_bars_were_rewritten_after_it_replays_its_signal_or_names_the_bar(
    tmp_path: Path,
) -> None:
    """money-fills-replay-zoo-mu-holds: the bar the desk read is kept in its story; a store whose
    bar was rewritten since names that bar (recorded close, stored close), never 'replayed HOLD'."""
    line, on, store = intraday.zoo_lines()[0], date(2026, 11, 17), tmp_path / "bars.db"
    start, n = venues.hours("LSE", on).open, [Decimal(100) + Decimal(k) / 5 for k in range(30)]
    rewritten = [*n[:20], n[20] + 3, *n[21:]]  #: the 21st bar's close rewritten later
    fives = [
        bars.Five(start + timedelta(minutes=5 * k), c, c, c - 1, c, 1)
        for k, c in enumerate(rewritten)
    ]
    with bars.writing(store) as round_:
        round_.five(line, fives)
    oid = f"20261117-zoo_micro_pullback_5m-{line.symbol}-0940B"
    buy = Fill("e1", oid, line.symbol, 1, n[20], on)
    five = partial(intraday.session, store)
    (named,) = replay(five, {}, [buy], {}, ROOM, RATES, read={oid: n[20]})
    assert (named.fill, named.field, named.recorded) == ("e1", "bar", f"{n[20]} read")
    assert str(n[20] + 3) in named.replayed and "09:40" in named.replayed
    (resent,) = replay(
        five, {}, [replace(buy, order_id=f"{oid}-r1")], {}, ROOM, RATES, read={oid: n[20]}
    )
    assert resent.field == "bar"


def test_a_zoo_buy_beside_five_desk_holdings_replays_as_it_was_recorded(
    lived: tuple[tuple[Fill, ...], dict[str, Decimal]],
) -> None:
    """The zoo's daily buy is counted against the zoo's own room, never the desk's five holdings."""
    base, line = lived[0][0], LINES[0]
    on = CLEAN[line][60].day
    desk = [
        replace(base, order_id=f"{on:%Y%m%d}-stranger-{s}", symbol=s, quantity=1, execution_id=s)
        for s in ("A", "B", "C", "D", "E")
    ]
    buy = replace(
        base,
        order_id=f"{on:%Y%m%d}-zoo_breakout_20_10-{line.symbol}",
        symbol=line.symbol,
        quantity=1,
        day=on,
        execution_id="z1",
    )
    assert replay(STORE, CLEAN, [*desk, buy], {}, ROOM, RATES) == ()
    (more,) = replay(STORE, CLEAN, [*desk, replace(buy, quantity=2)], {}, ROOM, RATES)
    assert (more.fill, more.field) == ("z1", "size")


def test_the_newest_code_decides_a_traded_day_again_and_each_order_it_would_send_otherwise_is_named(
    lived: tuple[tuple[Fill, ...], dict[str, Decimal]], monkeypatch: pytest.MonkeyPatch
) -> None:
    """money-shadow-run-every-order: the stops the desk raised are decided again by the newest stop
    rule; an unchanged rule names none, a planted change (a tighter trail) names each stop moved."""
    fills, raised = lived
    assert replay(STORE, CLEAN, fills, raised, ROOM, RATES) == ()
    monkeypatch.setattr(restop, "TRAIL_ATRS", 1)
    moved = replay(STORE, CLEAN, fills, raised, ROOM, RATES)
    assert moved and {m.field for m in moved} == {"stop move"}
    trailed = {f.execution_id for f in fills if f"{f.order_id}-trail" in raised}
    assert {m.fill for m in moved} <= trailed


def test_a_zoo_daily_buy_whose_bar_was_rewritten_since_names_the_bar_never_a_changed_signal(
    lived: tuple[tuple[Fill, ...], dict[str, Decimal]],
) -> None:
    """money-zoo-daily-replay-names-a-rewritten-bar: the close the desk read is kept in its story;
    a store whose last bar before the buy was rewritten since names that bar, not a signal."""
    base, line = lived[0][0], LINES[0]
    on = CLEAN[line][60].day
    oid = f"{on:%Y%m%d}-zoo_breakout_20_10-{line.symbol}"
    buy = replace(base, order_id=oid, symbol=line.symbol, quantity=1, day=on, execution_id="z1")
    kept = CLEAN[line][59].close
    assert replay(STORE, CLEAN, [buy], {}, ROOM, RATES, read={oid: kept}) == ()
    rewritten = [*CLEAN[line][:59], replace(CLEAN[line][59], close=kept + 3)]
    (named,) = replay(STORE, {**CLEAN, line: rewritten}, [buy], {}, ROOM, RATES, read={oid: kept})
    assert (named.fill, named.field) == ("z1", "bar")
    assert named.recorded == f"{kept} read"


def test_a_zoo_buy_the_story_kept_no_bar_for_is_counted_unjudged_never_told_as_a_changed_signal(
    tmp_path: Path,
) -> None:
    line, on, store = intraday.zoo_lines()[0], date(2026, 11, 17), tmp_path / "bars.db"
    start, n = venues.hours("LSE", on).open, [Decimal(100) + Decimal(k) / 5 for k in range(30)]
    fives = [
        bars.Five(start + timedelta(minutes=5 * k), c, c, c - 1, c, 1) for k, c in enumerate(n)
    ]
    with bars.writing(store) as round_:
        round_.five(line, fives)
    five = partial(intraday.session, store)
    oid = f"20261117-zoo_micro_pullback_5m-{line.symbol}-0935B"  #: the rule holds on this bar
    buy = Fill("e1", oid, line.symbol, 1, n[20], on)
    other = {"20261117-zoo_micro_pullback_5m-OTHER-0940B": n[20]}  #: the story kept other bars
    unjudged: list[str] = []
    assert replay(five, {}, [buy], {}, ROOM, RATES, read=other) == ()
    assert replay(five, {}, [buy], {}, ROOM, RATES, read=other, unjudged=unjudged) == ()
    assert unjudged == ["e1"]
    (signal,) = replay(five, {}, [buy], {}, ROOM, RATES, read={oid: n[19]})
    assert signal.field == "signal"
    (named,) = replay(five, {}, [buy], {}, ROOM, RATES, read={oid: n[19] + 3})
    assert named.field == "bar"


def test_a_stop_set_under_an_earlier_stop_rule_replays_as_the_rule_of_its_day_set_it(
    lived: tuple[tuple[Fill, ...], dict[str, Decimal]],
) -> None:
    """RB-273's stops: the 19 Dec replay told eight zoo stops of 23 Nov to 3 Dec as wrong, each
    10% under its fill as the zoo rule was before 2 ATR (5 Dec), and one stop raised on the trail
    before the gain's lock (13 Dec). A stop no rule of its day could set is still named."""
    rules = Rules(zoo_atr=date(2026, 12, 5), lock=date(2026, 12, 13))
    line = next(x for x in CLEAN if x.symbol == "L02")
    bars = CLEAN[line]
    i = next(k for k, b in enumerate(bars) if b.day == date(2025, 10, 6))
    oid = "20251006-zoo_ag06_failure_test-L02"  #: the rule asks to buy L02 on that close
    zoo = Fill("Z1", oid, "L02", 1, bars[i + 1].open, bars[i + 1].day)
    old = stop_under(line, zoo.price)
    assert replay(STORE, CLEAN, [zoo], {f"{oid}-stop": old}, ROOM, RATES, rules=rules) == ()
    wrong = {f"{oid}-stop": old - Decimal("0.01")}
    assert [m.field for m in replay(STORE, CLEAN, [zoo], wrong, ROOM, RATES, rules=rules)] == [
        "stop"
    ]
    fills, stops = lived
    buy = next(f for f in fills if f.quantity > 0 and f"{f.order_id}-trail" in stops)
    held = next(x for x in CLEAN if x.symbol == buy.symbol)
    floor, seen = stop_under(held, buy.price), CLEAN[held]
    after = [k for k in range(len(seen)) if seen[k].day > buy.day]
    trail = {k: restop.chandelier(held, seen[: k + 1], buy.day) for k in after}
    plain = {max(x for x in (floor, trail[k]) if x) for k in after}  #: before the gain's lock
    locked = {
        max(x for x in (floor, trail[k], restop.locked(buy.price, seen[k].close)) if x)
        for k in after
    }
    level = min(plain - locked)  #: a level only the rule before the lock reaches
    mine = {k: v for k, v in stops.items() if k.rpartition("-")[0] == buy.order_id}
    raised = {**mine, f"{buy.order_id}-stop": level}
    assert replay(STORE, CLEAN, [buy], raised, ROOM, RATES, rules=rules) == ()
    nowhere = {**mine, f"{buy.order_id}-stop": level + Decimal("0.00005")}
    found = replay(STORE, CLEAN, [buy], nowhere, ROOM, RATES, rules=rules)
    assert [m.field for m in found] == ["stop move"]


def test_a_buy_counted_at_its_live_price_replays_at_the_live_price_the_desk_kept(
    lived: tuple[tuple[Fill, ...], dict[str, Decimal]],
) -> None:
    """RB-273's sizes: ISF's 3 Dec buy, 186 recorded, replayed 187 at its bar alone; its shares
    were counted at the live 10.704. A buy sized again at its kept counted price replays clean;
    one with none kept is named not judged, never a wrong size; one share out is still named."""
    fills, stops = lived
    i = next(k for k, f in enumerate(fills) if f.quantity > 0)
    f = fills[i]
    line = next(x for x in CLEAN if x.symbol == f.symbol)
    live = [b for b in CLEAN[line] if b.day < f.day][-1].close * Decimal("1.05")
    kept = {f.order_id: live}
    (told,) = replay(STORE, CLEAN, fills[: i + 1], stops, ROOM, RATES, counted=kept, unjudged=[])
    assert told.field == "size" and int(told.replayed) < f.quantity, "the live price not used"
    gapped = [*fills[:i], replace(f, quantity=int(told.replayed))]
    assert replay(STORE, CLEAN, gapped, stops, ROOM, RATES, counted=kept, unjudged=[]) == ()
    unjudged: list[str] = []
    none = replay(STORE, CLEAN, gapped, stops, ROOM, RATES, counted={}, unjudged=unjudged)
    assert none == () and unjudged == [f.execution_id], "a buy with no kept price was judged"
    short = [*fills[:i], replace(f, quantity=int(told.replayed) - 1)]
    found = replay(STORE, CLEAN, short, stops, ROOM, RATES, counted=kept, unjudged=[])
    assert [m.field for m in found] == ["size"], "a share out not named"
    stopped = {**stops, f"{f.order_id}-stop": f.price * 2}
    again = replay(STORE, CLEAN, gapped, stopped, ROOM, RATES, counted={}, unjudged=[])
    assert [m.field for m in again] == [
        "stop move"
    ], "a buy with no kept price had its stop unchecked"
    with pytest.raises(ValueError):
        replay(STORE, CLEAN, gapped, stops, ROOM, RATES, counted={})
    shut = replace(ROOM, capital=ROOM.capital / 4)
    refused = replay(STORE, CLEAN, gapped, stops, shut, RATES, counted={}, unjudged=[])
    assert [m.field for m in refused] == ["refusal"], "a buy with no kept price skipped the gate"
    resend_id = f"{f.order_id}-r1"
    resent = [*fills[:i], replace(f, order_id=resend_id, quantity=int(told.replayed))]
    both = {f.order_id: live / 2, resend_id: live}  #: the cancelled first send kept its own price
    assert replay(STORE, CLEAN, resent, stops, ROOM, RATES, counted=both, unjudged=[]) == ()


def test_a_london_buy_made_before_the_fee_changed_replays_on_the_fee_of_its_day(
    lived: tuple[tuple[Fill, ...], dict[str, Decimal]],
) -> None:
    """RB-273's sizes: IB1T's 16 Nov buy, 385 recorded, replayed 386 on today's Tiered fee; it
    was sized on the fee of its day, at least 3 pounds an order. A London buy one share short at
    a room a pound over today's cost is named under today's fee and clean under its day's; one
    share out is still named."""
    fills, stops = lived
    london = {x.symbol for x in CLEAN if x.venue == "LSE"}
    f = next(f for f in fills if f.quantity > 0 and f.symbol in london)
    line = next(x for x in CLEAN if x.symbol == f.symbol)
    close = [b for b in CLEAN[line] if b.day < f.day][-1].close
    today = orders.cost(orders.Order("o", line, f.quantity, close, Decimal(1), close / 2))
    room = replace(ROOM, capital=(today + 1) * ROOM.holdings * line.leverage)
    short = replace(f, quantity=f.quantity - 1)
    told = replay(STORE, CLEAN, [short], stops, room, RATES)
    assert [(m.field, m.replayed) for m in told] == [("size", str(f.quantity))]
    rules = Rules(tiered=date(2026, 12, 5))
    assert replay(STORE, CLEAN, [short], stops, room, RATES, rules=rules) == ()
    out = replace(f, quantity=f.quantity - 2)
    found = replay(STORE, CLEAN, [out], stops, room, RATES, rules=rules)
    assert [m.field for m in found] == ["size"], "a share out not named"


def test_a_trail_raised_before_trails_kept_the_price_grid_replays_unrounded_as_the_rule_of_its_day(
    lived: tuple[tuple[Fill, ...], dict[str, Decimal]],
) -> None:
    """A stop raised before the desk floored a trail onto the price grid (8 Dec; 3LGO's, 5 Dec)
    rests at the unrounded trail: here L04's of 3 Oct 2024, a literal (the grid floors it)."""
    fills, stops = lived
    buy = next(f for f in fills if f.quantity > 0 and f"{f.order_id}-trail" in stops)
    held = next(x for x in CLEAN if x.symbol == buy.symbol)
    seen, floor = CLEAN[held], stop_under(held, buy.price)
    raws = []
    for k in range(restop.TRAIL_WINDOW, len(seen)):
        top = [b.high for b in seen[: k + 1] if b.day > buy.day]
        if not top:
            continue
        raw = max(top) - restop.TRAIL_ATRS * orders.atr(held, seen[: k + 1], restop.TRAIL_WINDOW)
        if floor < raw < seen[k].close and raw != restop.chandelier(held, seen[: k + 1], buy.day):
            raws.append(raw)
    assert buy.symbol == "L04", "the fixture's first trailed buy moved"
    assert raws[:1] == [Decimal("52.67909090909090909090909091")], "the unrounded trail moved"
    mine = {k: v for k, v in stops.items() if k.rpartition("-")[0] == buy.order_id}
    raised = {**mine, f"{buy.order_id}-stop": raws[0]}
    rules = simcity_fills.STOP_RULES  #: the command's own table: these months predate the grid
    assert replay(STORE, CLEAN, [buy], raised, ROOM, RATES, rules=rules) == ()
    today = replay(STORE, CLEAN, [buy], raised, ROOM, RATES, rules=Rules())
    assert [m.field for m in today] == ["stop move"]
    nowhere = {**mine, f"{buy.order_id}-stop": raws[0] + Decimal("0.00005")}
    found = replay(STORE, CLEAN, [buy], nowhere, ROOM, RATES, rules=rules)
    assert [m.field for m in found] == ["stop move"]
