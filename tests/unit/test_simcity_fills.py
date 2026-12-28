"""simcity_fills: the desk's real buys decided again from the bars before them come out the same;
a recorded size, stop or signal that differs fails naming the fill and the field."""

from __future__ import annotations

import ast
import csv
import shutil
import sys
from collections import Counter
from collections.abc import Iterator
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from functools import partial
from pathlib import Path
from typing import Any

import pytest

from desk import (
    bars,
    book,
    book_parts2,
    command,
    day,
    day_parts,
    intraday,
    keeper,
    orders,
    restop,
    simcity_fills,
    strategy,
    venues,
)
from desk.broker import Fill, Pretend
from desk.lines import YARDSTICK
from desk.orders import Settings, stop_under, strategy_of, zoo_level
from desk.rollup import Candle
from desk.simcity_fills import SCHEDULES, Mismatch, Rules, replay
from desk.strategy import STRATEGIES

sys.path.insert(0, str(Path(__file__).parents[1] / "scenes"))  #: the scenes' rehearsal data
from rehearsal import CLEAN as SCENE  # noqa: E402  the path above comes first
from rehearsal import LINES, SESSIONS

CLEAN = {**SCENE, YARDSTICK: SCENE[LINES[1]]}  #: the yardstick among its lines, as the scenes'
ROOM, RATES = Settings(Decimal(10_000)), {"GBP": Decimal(1), "USD": Decimal("0.79")}
STORE = partial(intraday.session, Path("no-store"))  #: the daily fills read no five-minute bar


@pytest.fixture(scope="module")
def desk_base(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The folder the shared life of the months is lived in (the desk's data folder)."""
    return tmp_path_factory.mktemp("desk")


@pytest.fixture(scope="module")
def counted() -> list[int]:
    """The holdings each day's end held, as the shared life's counts watched them."""
    return []


@pytest.fixture(scope="module", autouse=True)
def wired() -> Iterator[None]:
    """The months' desk trades the five's rules under names outside the five (twin_<rule>), so
    the trail and the thirds stay tested once the five keep their own exits."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(strategy, "STRATEGIES", {f"twin_{n}": r for n, r in STRATEGIES.items()})
        yield


@pytest.fixture(scope="module")
def lived(desk_base: Path, counted: list[int]) -> tuple[tuple[Fill, ...], dict[str, Decimal]]:
    """The scenes' months lived once at the pretend broker, each day's four owner counts
    watched against the broker's own shares: the desk's own ledger and stop levels."""
    publish, counts, added = day.publish, simcity_fills._Counts(), [0]

    def checked(root: Path, *rest: Any) -> day_parts.Record:
        new = book.fills(root)[added[0] :]
        added[0] += len(new)
        assert [m for f in new for m in counts.add(f)] == []
        assert counts.of(*simcity_fills._Owner) == dict(rest[1].holdings())
        counted.append(len(rest[1].holdings()))
        return publish(root, *rest)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(day, "publish", checked)
        return _lived(desk_base / command.ROOT)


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


def test_a_judged_strategys_share_replays_apart_from_the_desks_and_a_wrong_one_is_named(
    lived: tuple[tuple[Fill, ...], dict[str, Decimal]],
) -> None:
    """RB-388: its share spends no room of the desk's and its own size, line and stop are proved;
    go flat's sale of it, alone or beside the desk's, leaves the desk's holdings as they were. No
    stop kept is named, and one since raised is the level the stop rule reaches, or is named."""
    fills, stops = lived
    line, bars = YARDSTICK, CLEAN[YARDSTICK]
    first = next(b for b in bars if b.day >= CLEAN_FIRST)
    oid, at = f"{first.day:%Y%m%d}-inc_board trend blend-{line.symbol}", first.close
    buy, due = Fill("t1", oid, line.symbol, 1, at, first.day), stop_under(line, at)
    raised = [
        max(x for x in (due, restop.chandelier(line, seen, first.day), gain) if x)
        for seen in (bars[: i + 1] for i, b in enumerate(bars) if b.day > first.day)
        for gain in (restop.locked(at, seen[-1].close),)
    ]
    trail = next(x for x in raised if x > due)  #: the first level the stop rule raises it to

    def said(one: Fill, go: str = "goflat", **kept: Decimal) -> list[str]:
        name = f"{first.day:%Y%m%d}-{go}-{one.symbol}"
        sold = replace(one, execution_id="t2", order_id=name, quantity=-one.quantity)
        levels = {**stops, **{f"{oid}-{k}": v for k, v in kept.items()}}
        return [m.field for m in replay(STORE, CLEAN, [one, sold, *fills], levels, ROOM, RATES)]

    assert said(buy, stop=due) == said(buy, stop=trail, trail=trail) == []
    assert said(buy, go="inc_goflat", stop=due) == []
    assert said(buy) == said(buy, stop=due - 1) == said(buy, stop=due + 1) == ["stop"]
    assert said(buy, stop=at * 2, trail=at * 2) == ["stop move"]
    assert said(replace(buy, symbol="VTI")) == ["rule"]
    assert "size" in said(replace(buy, quantity=2), stop=due)
    twice = [buy, replace(buy, execution_id="t3", order_id=oid.replace("blend", "dual"))]
    levels = {**stops, **{f"{f.order_id}-stop": due for f in twice}}
    (more,) = replay(STORE, CLEAN, twice, levels, ROOM, RATES)
    assert (more.fill, more.field) == ("t3", "shares")


#: Each plant: its fills (the id's strategy, the line, the shares), and those named, by place.
MINE, OTHER, VUAG, RULE = "inc_board blend", "inc_board dual", YARDSTICK.symbol, "inc_rule"
LINED = [x.symbol for x in list(CLEAN)[:3]]
COUNTS: dict[str, tuple[list[tuple[str, str, int]], list[str]]] = {
    "a judged strategy sells what it bought": ([(MINE, VUAG, 1), (MINE, VUAG, -1)], []),
    "and buys again once flat": (
        [(MINE, VUAG, 1), (MINE, VUAG, -1), (OTHER, VUAG, 1), (OTHER, VUAG, -1)],
        [],
    ),
    "a judged strategy sells more than it holds": (
        [(MINE, VUAG, 1), (MINE, VUAG, -2)],
        ["1 shares"],
    ),
    "or a line it never bought": ([(MINE, VUAG, -1)], ["0 shares"]),
    "or the desk's shares": ([("stranger", VUAG, 3), (MINE, VUAG, -1)], ["1 shares"]),
    "it buys a second and a third share": (
        [(MINE, VUAG, 1), (MINE, VUAG, 1), (OTHER, VUAG, 1)],
        ["1 shares", "2 shares"],
    ),
    "a line past the side's two": (
        [(MINE, LINED[0], 1), (MINE, LINED[1], 1), (OTHER, LINED[2], 1)],
        ["2 lines"],
    ),
    "the zoo sells more than it holds": ([("zoo_x", VUAG, -1)], ["0 shares"]),
    "the zoo's sale is not the desk's": (
        [("stranger", VUAG, 3), ("zoo_x", VUAG, -1)],
        ["1 shares"],
    ),
    "the desk sells more than it holds": (
        [("stranger", VUAG, 3), ("rsi2", VUAG, -4)],
        ["1 shares"],
    ),
    "an INCUBATE rule sells more than it holds": ([(RULE, VUAG, -1)], ["0 shares"]),
    "an over-sale bought back is settled": ([("zoo_x", VUAG, -1), ("buyback", VUAG, 1)], []),
    "a buy-back past flat": ([("zoo_x", VUAG, -1), ("buyback", VUAG, 2)], ["1 size"]),
    "go flat of a line one side holds": ([(MINE, VUAG, 1), ("goflat", VUAG, -1)], []),
    "go flat of a line two sides hold": (
        [
            ("stranger", VUAG, 3),
            (MINE, VUAG, 1),
            ("goflat", VUAG, -3),
            ("inc_goflat", VUAG, -1),
        ],
        [],
    ),
    "go flat sells one side's share twice": (
        [(MINE, VUAG, 1), ("inc_goflat", VUAG, -1), ("inc_goflat", VUAG, -1)],
        ["2 shares"],
    ),
    "the zoo's shares sold under the incubation's name": (
        [("stranger", VUAG, 1), ("inc_goflat", VUAG, -1)],
        ["1 shares"],
    ),
}


@pytest.mark.parametrize("what", COUNTS)
def test_each_owners_shares_are_counted_after_every_fill_and_a_wrong_count_names_its_fill(
    what: str,
) -> None:
    """RB-388: the desk, the zoo, an INCUBATE rule and a judged strategy each answer for their own
    shares of a line, sales as well as buys."""
    rows, want = COUNTS[what]
    price = {x.symbol: CLEAN[x][0].close for x in CLEAN}
    told = [
        Fill(str(n), f"20240902-{who}-{at}", at, shares, price[at], CLEAN_FIRST)
        for n, (who, at, shares) in enumerate(rows)
    ]
    counts, wrong = simcity_fills._Counts(), list[Mismatch]()
    for f in told:
        wrong += counts.add(f)
    wrong += [m for left in counts.short.values() for m in left]
    assert [f"{m.fill} {m.field}" for m in wrong] == want
    total = Counter[str]()
    for f in told:
        total[f.symbol] += f.quantity
    assert counts.of(*simcity_fills._Owner) == {x: n for x, n in total.items() if n}
    sales = [f for f in told if f.quantity < 0]
    if len(sales) == len(told):  #: the replay itself tells them, a sale having no decision
        found = replay(STORE, CLEAN, told, {}, ROOM, RATES)
        assert [f"{m.fill} {m.field}" for m in found] == want


@pytest.mark.usefixtures("lived")
def test_the_owners_counts_add_up_to_the_brokers_own_shares_after_every_day(
    counted: list[int],
) -> None:
    """The months lived: at each day's end the four counts together are what the broker holds."""
    assert len(counted) > 50 and max(counted) >= 3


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


def test_the_command_sizes_each_desk_buy_at_the_live_price_its_size_row_kept(
    lived: tuple[tuple[Fill, ...], dict[str, Decimal]],
    desk_base: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Root-blocker row 751: the nightly replay of 23 Dec still read ISF's 3 Dec buy as 187 where
    the ledger kept 186, as the command hands the replay no live price, though each buy's size
    row keeps the price its shares were counted at. The command sizes a desk buy at that kept
    price, and names a buy with no size row as not judged, never a wrong size."""
    root = tmp_path / command.ROOT
    shutil.copytree(desk_base, tmp_path, dirs_exist_ok=True)
    fills, stops = lived
    i = next(k for k, f in enumerate(fills) if f.quantity > 0)
    f = fills[i]
    line = next(x for x in CLEAN if x.symbol == f.symbol)
    live = [b for b in CLEAN[line] if b.day < f.day][-1].close * Decimal("1.05")
    kept = {f.order_id: live}
    (told,) = replay(STORE, CLEAN, fills[: i + 1], stops, ROOM, RATES, counted=kept, unjudged=[])
    ledger, sizes = root / book_parts2.LEDGER, root / book_parts2.SIZE_FILE
    with ledger.open(newline="", encoding="utf-8") as read:
        rows = list(csv.reader(read))
    upto = next(k for k, r in enumerate(rows) if r and r[0] == f.execution_id)
    rows[upto][3] = told.replayed  #: the desk bought what its live price gave
    with ledger.open("w", newline="", encoding="utf-8") as write:
        csv.writer(write).writerows(rows[: upto + 1])
    with sizes.open(newline="", encoding="utf-8") as read:
        kept_rows = list(csv.reader(read))
    for r in kept_rows:
        if r and r[0] == f.order_id:
            r[-1] = str(live)  #: the size row keeps the live price it was counted at
    with sizes.open("w", newline="", encoding="utf-8") as write:
        csv.writer(write).writerows(kept_rows)
    monkeypatch.setattr(keeper, "saved", lambda *_: (CLEAN, ()))
    monkeypatch.setattr(command, "rates", lambda *_: RATES)
    monkeypatch.setattr(simcity_fills, "STOP_RULES", Rules())
    monkeypatch.setattr(simcity_fills, "SCHEDULES", {date.min: orders.FEES})
    monkeypatch.setattr(simcity_fills, "CAPITALS", {date.min: ROOM.capital})
    env = {"KESTREL2_DATA": str(tmp_path)}
    assert simcity_fills.main(env) == 0, capsys.readouterr().out
    capsys.readouterr()
    with sizes.open("w", newline="", encoding="utf-8") as write:
        csv.writer(write).writerows(r[:-1] if r[0] == f.order_id else r for r in kept_rows)
    later = orders.Order("later", line, 1, live, Decimal(1), live / 2)
    book_parts2.keep_size(root, later)  #: a later buy rewrites the rows: the old one stays short
    assert simcity_fills.main(env) == 0, "a size row kept before its live price was guessed"
    assert f.execution_id in capsys.readouterr().out, "a size row with no live price not named"
    with sizes.open("w", newline="", encoding="utf-8") as write:
        csv.writer(write).writerows(r for r in kept_rows if r[0] != f.order_id)
    assert simcity_fills.main(env) == 0, "a buy with no size row was sized at its bar alone"
    assert f.execution_id in capsys.readouterr().out, "a buy with no size row was not named"


def test_the_command_replays_each_buy_at_the_live_price_its_size_row_kept_and_names_one_with_none(
    lived: tuple[tuple[Fill, ...], dict[str, Decimal]],
    desk_base: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Root-blocker row 751: the nightly replay of 23 Dec still read ISF's 3 Dec buy as 187 where
    the ledger kept 186, as the command hands the replay no live price, though each buy's size
    row keeps the price its shares were counted at. The command sizes a desk buy at that kept
    price, and names a buy with no size row as not judged, never a wrong size."""
    root = tmp_path / command.ROOT
    shutil.copytree(desk_base, tmp_path, dirs_exist_ok=True)
    fills, stops = lived
    i = next(k for k, f in enumerate(fills) if f.quantity > 0)
    f = fills[i]
    line = next(x for x in CLEAN if x.symbol == f.symbol)
    live = [b for b in CLEAN[line] if b.day < f.day][-1].close * Decimal("1.05")
    kept = {f.order_id: live}
    (told,) = replay(STORE, CLEAN, fills[: i + 1], stops, ROOM, RATES, counted=kept, unjudged=[])
    ledger, sizes = root / book_parts2.LEDGER, root / book_parts2.SIZE_FILE
    with ledger.open(newline="", encoding="utf-8") as read:
        rows = list(csv.reader(read))
    upto = next(k for k, r in enumerate(rows) if r and r[0] == f.execution_id)
    rows[upto][3] = told.replayed  #: the desk bought what its live price gave
    with ledger.open("w", newline="", encoding="utf-8") as write:
        csv.writer(write).writerows(rows[: upto + 1])
    with sizes.open(newline="", encoding="utf-8") as read:
        kept_rows = list(csv.reader(read))
    for r in kept_rows:
        if r and r[0] == f.order_id:
            r[-1] = str(live)  #: the size row keeps the live price it was counted at
    with sizes.open("w", newline="", encoding="utf-8") as write:
        csv.writer(write).writerows(kept_rows)
    monkeypatch.setattr(keeper, "saved", lambda *_: (CLEAN, ()))
    monkeypatch.setattr(command, "rates", lambda *_: RATES)
    monkeypatch.setattr(simcity_fills, "STOP_RULES", Rules())
    monkeypatch.setattr(simcity_fills, "SCHEDULES", {date.min: orders.FEES})
    monkeypatch.setattr(simcity_fills, "CAPITALS", {date.min: ROOM.capital})
    env = {"KESTREL2_DATA": str(tmp_path)}
    assert simcity_fills.main(env) == 0, capsys.readouterr().out
    twice = [[*r[:-1], str(live * 2)] if r[0] == f.order_id else r for r in kept_rows]
    with sizes.open("w", newline="", encoding="utf-8") as write:
        csv.writer(write).writerows(twice)  #: shares counted at twice the price
    assert simcity_fills.main(env) == 1, "a doubled kept price was not named"
    assert f"fill {f.execution_id}: size" in capsys.readouterr().out
    with sizes.open("w", newline="", encoding="utf-8") as write:
        csv.writer(write).writerows(r[:-1] if r[0] == f.order_id else r for r in kept_rows)
    later = orders.Order("later", line, 1, live, Decimal(1), live / 2)
    book_parts2.keep_size(root, later)  #: a later buy rewrites the rows: the old one stays short
    assert simcity_fills.main(env) == 0, "a size row kept before its live price was guessed"
    assert f.execution_id in capsys.readouterr().out, "a size row with no live price not named"
    with sizes.open("w", newline="", encoding="utf-8") as write:
        csv.writer(write).writerows(r for r in kept_rows if r[0] != f.order_id)
    assert simcity_fills.main(env) == 0, "a buy with no size row was sized at its bar alone"
    assert f.execution_id in capsys.readouterr().out, "a buy with no size row was not named"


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


def test_a_buy_after_a_buy_back_past_flat_is_named_never_a_crash() -> None:
    """Root-blocker row 466 (1): the buy-back's extra share has no opening buy; the next buy of
    that side is named, and the replay goes on."""
    price = {x.symbol: CLEAN[x][0].close for x in CLEAN}
    rows = [("zoo_x", VUAG, -1), ("buyback", VUAG, 2), ("zoo_x", VUAG, 1)]
    told = [
        Fill(str(n), f"20240902-{who}-{at}", at, q, price[at], CLEAN_FIRST)
        for n, (who, at, q) in enumerate(rows)
    ]
    counts, wrong = simcity_fills._Counts(), list[Mismatch]()
    for f in told:
        wrong += counts.add(f)
    assert [f"{m.fill} {m.field}" for m in wrong] == ["1 size", "2 shares"]


def test_the_months_are_lived_once_for_every_test_that_reads_them_as_lived() -> None:
    """RB-891: each life of the scenes' months costs 16 to 45 seconds; one shared life serves
    every test that reads it, and only the earlier fee schedule's test lives them on its own."""
    tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
    living = [
        f.name
        for f in tree.body
        if isinstance(f, ast.FunctionDef)
        and f.name != "_lived"
        and any(isinstance(n, ast.Name) and n.id == "_lived" for n in ast.walk(f))
    ]
    tests = [name for name in living if name.startswith("test_")]
    shared = [name for name in living if not name.startswith("test_")]
    assert tests == [
        "test_a_buy_sized_under_an_earlier_fee_schedule_replays_under_the_fees_of_its_day"
    ], f"tests living the months again by themselves: {tests}"
    assert len(shared) == 1, f"the months lived by {shared}, not one shared life"


def test_a_rules_buy_onto_a_strangers_or_a_buy_backs_shares_is_named_the_lines_holder() -> None:
    """RB-466: the holder is the rule that bought, never lost behind shares no rule opened."""
    on = date(2026, 12, 1)

    def fill(name: str, quantity: int, n: int) -> Fill:
        return Fill(f"e{n}", f"20261201-{name}-NVDA", "NVDA", quantity, Decimal(10), on)

    counts = simcity_fills._Counts()
    counts.add(fill("stranger", 2, 1))
    assert counts.rules(simcity_fills._Owner.DESK) == {}, "a stranger's shares are no rule's"
    counts.add(fill("rsi2", 3, 2))
    assert counts.rules(simcity_fills._Owner.DESK) == {"NVDA": "rsi2"}
    past = simcity_fills._Counts()
    for n, (name, quantity) in enumerate(
        (("rsi2", 1), ("goflat", -2), ("buyback", 3), ("rsi2", 1))
    ):
        past.add(fill(name, quantity, n))
    assert past.rules(simcity_fills._Owner.DESK) == {"NVDA": "rsi2"}


def test_a_trailed_world_trails_a_rule_outside_the_five(
    lived: tuple[tuple[Fill, ...], dict[str, Decimal]],
) -> None:
    """money-simcity-trails-on-a-rule-outside-the-five: the months' raised stops all sit under
    holdings of a rule outside the five, so the trail stays tested once the five keep their own."""
    _, levels = lived
    trailed = [k.removesuffix("-trail") for k in levels if k.endswith("-trail")]
    assert trailed
    assert [o for o in trailed if strategy_of(o) in STRATEGIES] == []
