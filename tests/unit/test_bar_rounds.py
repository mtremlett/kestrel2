"""The step's intraday round (R-RUNNER-202): at each five-minute bar the rule's round is made
once, a restart mid-session sends nothing twice, and with no rule the day is unchanged."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from functools import partial
from pathlib import Path
from threading import Thread
from typing import ClassVar
from unittest.mock import Mock

import pytest
import test_placing as tp
from test_reports import END
from test_running import FLAT_, MON, _desk, _step

from desk import (
    bar_rounds,
    bars,
    book,
    command,
    day,
    handpark,
    intraday,
    keeper_live,
    kill,
    live,
    paper,
    rounds,
    running,
    running_notes,
    venues,
    watch,
)
from desk.broker import Disconnected, Fill, Pretend
from desk.intraday import Span
from desk.lines import YARDSTICK, Line
from desk.orders import ZOO_DAY, ZOO_ROOM, Order, is_zoo
from desk.rollup import Candle
from desk.spans import Five, Timed
from desk.store import Bar
from desk.strategy import Action


@pytest.fixture(autouse=True)
def _quoted(monkeypatch: pytest.MonkeyPatch) -> None:
    """These tests trade lines whose spread is quoted (the guard's test removes one)."""
    monkeypatch.setattr(
        bar_rounds,
        "QUOTED",
        dict.fromkeys(("VUAG", "Z", "A", "B", *(f"Z{i}" for i in range(20))), Decimal("0.0005")),
    )


class _Flip:
    """In the market on every other bar, from the first."""

    span: ClassVar[Span] = Span.FIVE_MINUTES

    def step(self, bar: Candle, holding: bool) -> bool:  # noqa: ARG002 - the rule's template
        return bar.start.minute // 5 % 2 == 0


def test_a_step_at_each_bar_makes_its_round_once_and_a_restart_sends_nothing_twice(
    tmp_path: Path,
) -> None:
    desk, today = _desk(tmp_path)[0], MON.date()
    open_ = venues.hours("LSE", today).open
    kill.drill(tmp_path, open_)
    broker = Pretend({YARDSTICK: [Bar(today, *(Decimal(40),) * 4, 1)]}, {})
    broker.open(today)
    live = running_notes.Desk(**{**desk.__dict__, "rules": {"flip": _Flip}})
    sent = []
    for minutes in (0, 5, 5, 10, 10, 15):  # the bar's close; a restart re-runs the same moment
        bar_rounds._intraday(live, broker, "LSE", open_ + timedelta(minutes=minutes), [])  # type: ignore[arg-type]
        sent.append(book.positions(tmp_path).get("VUAG", 0))
    assert sent[0] == 0 and sent[1] == sent[2] > 0 and sent[3] == sent[4] == 0 and sent[5] > 0
    assert [f.order_id.split("-")[-1] for f in book.fills(tmp_path) if f.quantity != 0][:3] == [
        "0800B",
        "0805S",
        "0810B",
    ]
    assert (
        len([n for n in running_notes.notes(tmp_path) if n.what != "unquoted LSE"]) == 3
    )  # a bar that sent nothing leaves no note
    assert rounds._pending(tmp_path, open_, None, False) == []  # the look failed: no round


def test_the_zoo_is_off_by_default_and_trades_one_share_labelled_only_behind_its_switch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (desk, post), today = _desk(tmp_path), MON.date()
    assert not desk.zoo and not command._desk(tmp_path, desk.post, tmp_path).zoo  # OFF by default
    (tmp_path / running.ZOO_ON).touch()
    assert command._desk(tmp_path, desk.post, tmp_path).zoo  # the one paper switch turns it on
    open_ = venues.hours("LSE", today).open
    kill.drill(tmp_path, open_)
    broker = Pretend({YARDSTICK: [Bar(today, *(Decimal(40),) * 4, 1)]}, {})
    broker.open(today)
    assert len(intraday.ZOO_RULES) == 7 and all(is_zoo(f"d-{n}-L") for n in intraday.ZOO_RULES)
    monkeypatch.setattr(intraday, "ZOO_RULES", {"zoo_flip": _Flip})
    bar_rounds._intraday(desk, broker, "LSE", open_ + timedelta(minutes=5), [])  # type: ignore[arg-type]
    assert book.positions(tmp_path).get("VUAG", 0) == 0  # switch off: the zoo sends nothing
    zoo, parked = replace(desk, zoo=True), tmp_path / handpark.FILE
    parked.write_text("symbol,who,why\nVUAG,him,a test\n", encoding="utf-8")
    bar_rounds._intraday(zoo, broker, "LSE", open_ + timedelta(minutes=5), [])  # type: ignore[arg-type]
    assert "parked by hand" in running_notes.notes(tmp_path)[-1].words  # the daily buy's refusals
    parked.unlink()
    bar_rounds._intraday(zoo, broker, "LSE", open_ + timedelta(minutes=5), [])  # type: ignore[arg-type]
    assert book.positions(tmp_path)["VUAG"] == 1  # tiny: one share, through the one gate
    assert [f.order_id for f in book.fills(tmp_path)][0].split("-")[1] == "zoo_flip"
    assert running_notes.MACHINERY in running_notes.notes(tmp_path)[-1].words
    later = open_ + timedelta(minutes=6)  # his waking hours: each note of the day is told...
    running._say(zoo, later, running.UNASKED)
    zoo_said = [c.args[0] for c in post.call_args_list if "zoo_flip" in c.args[0]]
    assert zoo_said == [f"{later:%H:%M} UK · VUAG · zoo_flip · BUY · 1 share · 40"]  # its fill
    assert "1 of 2 orders filled" in bar_rounds.zoo_hour(tmp_path, later)  # it is the hour's line


def test_an_intraday_order_keeps_its_chain_with_the_bar_it_read_before_it_is_sent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    desk, today = _desk(tmp_path)[0], MON.date()
    open_ = venues.hours("LSE", today).open
    kill.drill(tmp_path, open_)
    broker = Pretend({YARDSTICK: [Bar(today, *(Decimal(40),) * 4, 1)]}, {})
    broker.open(today)
    monkeypatch.setattr(intraday, "ZOO_RULES", {"zoo_flip": _Flip})
    both = replace(desk, zoo=True, rules={"flip": _Flip})
    bar_rounds._intraday(both, broker, "LSE", open_ + timedelta(minutes=5), [])  # type: ignore[arg-type]
    rows = [r.split(",") for r in (tmp_path / book.STORY).read_text(encoding="utf-8").splitlines()]
    assert sorted(r[8] for r in rows) == ["", "", book.SENDING, book.SENDING]  # each: before, after
    kept = {link.order_id: link for link in book.chains(tmp_path)}
    assert {i.split("-")[1] for i in kept} == {"flip", "zoo_flip"}
    assert all(k.bar_close == Decimal(40) and k.bar_day == today for k in kept.values())
    assert {k.order_id for k in kept.values()} == {f.order_id for f in book.fills(tmp_path)}
    monkeypatch.setattr(day, "_send", Mock(side_effect=RuntimeError("down")))
    with pytest.raises(RuntimeError, match="down"):
        bar_rounds._intraday(both, broker, "LSE", open_ + timedelta(minutes=10), [])  # type: ignore[arg-type]
    last = (tmp_path / book.STORY).read_text(encoding="utf-8").splitlines()[-1].split(",")
    assert last[8] == book.SENDING and last[0].endswith("S")  # the raised send is still traceable


@pytest.mark.parametrize(
    ("line", "held", "words"),
    [
        (replace(YARDSTICK, isa=False), {}, "ISA"),
        (replace(YARDSTICK, retail=False), {}, "retail"),
        (YARDSTICK, {"VUAG": 3}, "held already"),
    ],
)
def test_an_intraday_buy_gets_the_daily_buys_refusals(
    tmp_path: Path, line: object, held: dict[str, int], words: str
) -> None:
    desk, at = _desk(tmp_path)[0], venues.hours("LSE", MON.date()).open
    buy = intraday.IntradayDecision("flip", "VUAG", at, Action.BUY)
    said = bar_rounds._order(desk, desk.room, buy, line, "id", Decimal(40), held)  # type: ignore[arg-type]
    assert isinstance(said, str) and "not sent" in said and words in said


def test_an_intraday_buy_of_a_line_under_its_200_day_average_is_refused_saying_why(
    tmp_path: Path,
) -> None:
    falling = [replace(FLAT_[0], close=Decimal(300 - n)) for n in range(200)]  # his 26 Nov filter
    desk, at = _desk(tmp_path, VUAG=falling)[0], venues.hours("LSE", MON.date()).open
    buy = intraday.IntradayDecision("zoo_flip", "VUAG", at, Action.BUY)
    said = bar_rounds._order(desk, ZOO_DAY, buy, YARDSTICK, "1-zoo_flip-VUAG", Decimal(40), {})
    assert said == "1-zoo_flip-VUAG: not sent, VUAG closed under its 200-day average", said


def test_an_intraday_buy_is_refused_naming_its_index_line_when_that_line_is_parked_or_stale_and_a_sell_still_goes(  # noqa: E501 - the named check
    tmp_path: Path,
) -> None:
    desk, at = _desk(tmp_path)[0], venues.hours("LSE", MON.date()).open
    buy = intraday.IntradayDecision("flip", "VUAG", at, Action.BUY)
    sell = intraday.IntradayDecision("flip", "VUAG", at, Action.SELL)
    held, want = desk.held, "1-flip-VUAG: not sent, ISF, the LSE index line, has no fresh bars"
    assert not isinstance(
        bar_rounds._order(desk, desk.room, buy, YARDSTICK, "1-flip-VUAG", Decimal(40), {}), str
    )
    stale = {ln: s[:-3] if ln.symbol == "ISF" else s for ln, s in held(MON.date())[0].items()}
    parked = {ln: s for ln, s in held(MON.date())[0].items() if ln.symbol != "ISF"}
    for given in (stale, parked):
        shut = replace(desk, held=Mock(return_value=(given, set())))
        said = bar_rounds._order(shut, desk.room, buy, YARDSTICK, "1-flip-VUAG", Decimal(40), {})
        assert said == want, said
        gone = bar_rounds._order(
            shut, desk.room, sell, YARDSTICK, "1-flip-VUAG", Decimal(40), {"VUAG": 3}
        )
        assert not isinstance(gone, str)


def test_a_zoo_buy_is_sized_on_the_zoos_own_holdings_never_the_desks(tmp_path: Path) -> None:
    desk, at = _desk(tmp_path)[0], venues.hours("LSE", MON.date()).open
    full = {f"A{n}": 1 for n in range(20)}  # the desk's twenty: no zoo fill names one
    buy = intraday.IntradayDecision("zoo_flip", "VUAG", at, Action.BUY)
    zoo = bar_rounds._order(
        desk, ZOO_ROOM, buy, YARDSTICK, "1-zoo_flip-VUAG-0805B", Decimal(40), full
    )
    assert isinstance(zoo, Order)  # 23 Nov: 133 zoo buys refused "holdings already" (book.side)
    mine = bar_rounds._order(
        desk, desk.room, buy, YARDSTICK, "1-flip-VUAG-0805B", Decimal(40), full
    )
    assert isinstance(mine, str) and "20 holdings already" in mine  # the desk's own cap holds


def test_a_zoo_rules_intraday_buy_of_a_line_the_desk_holds_is_never_refused_as_held_already(
    tmp_path: Path,
) -> None:
    desk, at = _desk(tmp_path)[0], venues.hours("LSE", MON.date()).open
    held, close = {"VUAG": 3}, Decimal(40)  # the desk's 3 VUAG, the zoo's none: as the daily zoo
    buy = intraday.IntradayDecision("zoo_flip", "VUAG", at, Action.BUY)
    zoo = bar_rounds._order(desk, ZOO_DAY, buy, YARDSTICK, "1-zoo_flip-VUAG-0805B", close, held)
    assert isinstance(zoo, Order), zoo  # bought beside the desk's shares (one: _rule_round)
    mine = bar_rounds._order(desk, desk.room, buy, YARDSTICK, "1-flip-VUAG-0805B", close, held)
    assert isinstance(mine, str) and "held already" in mine  # the desk's own: the whole book
    book._record(tmp_path, [Fill("z.1", "1-zoo_flip-VUAG-0800B", "VUAG", 1, close, MON.date())])
    again = bar_rounds._order(desk, ZOO_DAY, buy, YARDSTICK, "1-zoo_flip-VUAG-0805B", close, held)
    assert isinstance(again, str) and "held already" in again  # the zoo's own share: refused


def test_a_zoo_rules_five_minute_buy_rests_two_atrs_of_its_own_candles(tmp_path: Path) -> None:
    desk, at, D40 = _desk(tmp_path)[0], venues.hours("LSE", MON.date()).open, Decimal(40)
    candles = [
        Candle(at + timedelta(minutes=5 * i), D40, Decimal(41), D40, D40, 1, "ibkr")
        for i in range(20)
    ]  # a range of 1 a bar: 2 ATR(14) is 2 under the 40 close, tighter than the 10% floor of 36
    zoo = intraday.IntradayDecision("zoo_flip", "VUAG", at, Action.BUY)
    oid, close = "1-zoo_flip-VUAG-0805B", Decimal(40)
    own = bar_rounds._order(desk, ZOO_DAY, zoo, YARDSTICK, oid, close, {}, candles)
    assert isinstance(own, Order) and own.stop == Decimal(38)
    wide = [replace(c, high=Decimal(60), low=Decimal(20)) for c in candles]  # 2 ATR: past 0
    floor = bar_rounds._order(desk, ZOO_DAY, zoo, YARDSTICK, oid, close, {}, wide)
    assert isinstance(floor, Order) and floor.stop == Decimal(36), "the 10% floor is kept"


def test_londons_round_waits_for_nine_after_the_dead_window(tmp_path: Path) -> None:
    look = watch.Look(MON, (), {})  # R-RUNNER-453: no London market order before 09:00 has filled
    assert rounds._pending(tmp_path, MON.replace(hour=8, minute=10), look) == []
    assert rounds._pending(tmp_path, MON.replace(hour=9, minute=5), look) == ["LSE"]


def test_the_steps_intraday_round_sends_through_a_broker_that_takes_an_order_dated_today(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    desk = replace(_desk(tmp_path, IITU=FLAT_)[0], rules={"flip": _Flip})
    now, bar = datetime(2026, 12, 1, 9, 5, tzinfo=UTC), Mock()  # R-RUNNER-468: 143 refused
    monkeypatch.setattr(watch, "look", lambda *_, **__: watch.Look(now, (), {}))
    monkeypatch.setattr(rounds, "_round", Mock())
    monkeypatch.setattr(bar_rounds, "_intraday", bar)
    _step(monkeypatch, desk, now, [END], tp.EMPTY)
    monkeypatch.setattr(paper, "dial", Mock(side_effect=ConnectionRefusedError))
    with pytest.raises(Disconnected):  # past the session's gate: only the gateway is left
        bar.call_args.args[1]._cleared(replace(tp.SALE, session=now.date()))


def test_a_dear_zoo_buy_is_judged_by_the_zoo_day_and_its_total_never_passes_the_pounds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    desk, at = replace(_desk(tmp_path)[0], zoo=True), venues.hours("LSE", MON.date()).open
    buy = intraday.IntradayDecision("zoo_flip", "VUAG", at, Action.BUY)
    dear = Decimal(
        300
    )  # over a fifth of the zoo's 1,000 pounds: ZOO_ROOM refuses, ZOO_DAY does not
    assert isinstance(
        bar_rounds._order(desk, ZOO_DAY, buy, YARDSTICK, "1-zoo_flip-VUAG-0805B", dear, {}), Order
    )
    monkeypatch.setattr(intraday, "ZOO_RULES", {"zoo_flip": _Flip})
    monkeypatch.setattr(
        bar_rounds,
        "_latest",
        lambda *_: {"VUAG": [Mock(close=dear, start=at - timedelta(minutes=5))]},
    )
    monkeypatch.setattr(intraday, "today", lambda *_: [buy])
    monkeypatch.setattr(day, "_zoo_full", lambda *_: "over the zoo's pounds")
    sent = Mock()
    monkeypatch.setattr(day, "_send", sent)
    words = bar_rounds._rule_round(desk, Mock(), "LSE", at, "zoo_flip", _Flip, [])
    assert words == ["over the zoo's pounds"] and not sent.called


@pytest.mark.parametrize("cap", [6, paper.MAX_ORDERS])
def test_rounds_send_the_cap_each_round_until_all_twenty_are_sent_at_any_cap(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cap: int
) -> None:
    desk, at = replace(_desk(tmp_path)[0], zoo=True), venues.hours("LSE", MON.date()).open
    lines = tuple(replace(YARDSTICK, symbol=f"Z{i}") for i in range(20))
    placed: list[str] = []  # R-RUNNER-507: 20 zoo buys at one bar, each waiting up to 120 s
    candle = Mock(close=Decimal(40), start=at - timedelta(minutes=5))
    monkeypatch.setattr(intraday, "ZOO_RULES", {"zoo_flip": _Flip})
    monkeypatch.setattr(intraday, "zoo_lines", lambda: lines)
    monkeypatch.setattr(bar_rounds, "_latest", lambda *_: {ln.symbol: [candle] for ln in lines})
    monkeypatch.setattr(
        intraday,
        "today",
        lambda *_: [
            intraday.IntradayDecision("zoo_flip", ln.symbol, at, Action.BUY) for ln in lines
        ],
    )

    def fake(_root: Path, _broker: object, order: Order, *_: object) -> book.Sent:
        placed.extend({order.order_id} - set(placed))
        return book.Sent(order.order_id, 1, None, None)

    class Broker:
        def report(self, order_id: str) -> object | None:
            return object() if order_id in placed else None

    monkeypatch.setattr(book, "send", fake)
    monkeypatch.setattr(paper, "MAX_ORDERS", cap)
    for want in [*range(cap, 20, cap), 20]:  # the cap each round, then the rest
        bar_rounds._intraday(desk, Broker(), "LSE", at, [])  # type: ignore[arg-type]
        assert len(placed) == want and len(set(placed)) == want  # the rest wait, none twice


def test_a_zoo_buy_is_refused_by_name_while_a_zoo_line_held_has_no_rate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The zoo's total counts each zoo line at the day's rate: a dollar line held on a day the
    dollar has no rate in pounds leaves the total uncounted, so a zoo buy is refused, saying so,
    never counted at a guessed rate nor the day stopped (SimCity's no-rate night, 5 Dec)."""
    usd, gbp = Line("Z", "US", "USD", 1), Line("Y", "LSE", "GBP", 1)
    monkeypatch.setattr(intraday, "zoo_lines", lambda: (usd, gbp))
    book._record(tmp_path, [Fill("z.1", "20251110-zoo_in-Z", "Z", 1, Decimal(50), MON.date())])
    order = Order("20251111-zoo_in-Y", gbp, 1, *map(Decimal, (50, 1, 45)))
    why = day._zoo_full(tmp_path, order, {"GBP": Decimal(1)})
    assert why is not None and "no rate in pounds for USD" in why


def test_an_intraday_buy_on_a_line_with_no_rate_today_is_refused_by_name_and_the_others_trade(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A dollar line on a day the dollar has no rate in pounds is refused by name, as the daily
    round's Fault (#3136, pattern 20); the venue's other line still trades, never a KeyError."""
    desk, at = _desk(tmp_path, Mock(return_value={"GBP": Decimal(1)}))[0], MON
    usd, sent = Line("Z", "LSE", "USD", 1), Mock(return_value=book.Sent("VUAG", 1, None, None))
    buys = [intraday.IntradayDecision("zoo_flip", s, at, Action.BUY) for s in ("Z", "VUAG")]
    monkeypatch.setattr(intraday, "ZOO_RULES", {"zoo_flip": _Flip})
    monkeypatch.setattr(intraday, "zoo_lines", lambda: (usd, YARDSTICK))
    bar = [Mock(close=Decimal(40), start=at - timedelta(minutes=5))]
    monkeypatch.setattr(bar_rounds, "_latest", lambda *_: dict.fromkeys(("Z", "VUAG"), bar))
    monkeypatch.setattr(intraday, "today", lambda *_: buys)
    monkeypatch.setattr(day, "_send", sent)
    words = bar_rounds._rule_round(desk, Mock(), "LSE", at, "zoo_flip", _Flip, [])
    assert "no rate in pounds for USD today" in words[0] and "VUAG" in words[1], words
    assert [c.args[2].line for c in sent.call_args_list] == [YARDSTICK]


def test_an_intraday_buy_correlated_past_the_cap_with_a_held_line_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Q4 (R-PAPER-36): the desk's intraday buy meets the daily one's exposure and correlation
    caps; VUAG moves day for day with the IITU held, so the gate refuses it before the broker."""
    desk, at = _desk(tmp_path, IITU=FLAT_)[0], venues.hours("LSE", MON.date()).open
    kill.drill(tmp_path, at)
    book._record(tmp_path, [Fill("i.1", "20261113-flip-IITU", "IITU", 5, Decimal(40), MON.date())])
    buy = intraday.IntradayDecision("flip", "VUAG", at, Action.BUY)
    ended = Mock(close=Decimal(40), start=at - timedelta(minutes=5))
    monkeypatch.setattr(bar_rounds, "_latest", lambda *_: {"VUAG": [ended]})
    monkeypatch.setattr(intraday, "today", lambda *_: [buy])
    broker = Pretend({YARDSTICK: [Bar(MON.date(), *(Decimal(40),) * 4, 1)]}, {})
    broker.open(MON.date())
    words = bar_rounds._rule_round(desk, broker, "LSE", at, "flip", _Flip, [])  # type: ignore[arg-type]
    assert len(words) == 1 and "correlated 1.00 with held IITU" in words[0], words
    assert "VUAG" not in book.positions(tmp_path)


def test_an_intraday_round_sends_nothing_on_a_line_with_no_quoted_spread_names_it_once_and_every_other_line_trades(  # noqa: E501 - the named check
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    desk, at = _desk(tmp_path)[0], venues.hours("LSE", MON.date()).open
    kill.drill(tmp_path, at)
    broker = Pretend({YARDSTICK: [Bar(MON.date(), *(Decimal(40),) * 4, 1)]}, {})
    broker.open(MON.date())
    bare = Line("BARE", "LSE", "GBP", 1)
    monkeypatch.setattr(bar_rounds, "LINES", (bare, YARDSTICK))
    live = running_notes.Desk(**{**desk.__dict__, "rules": {"flip": _Flip}})
    seen = []

    def latest(_desk: object, lines: dict[str, Line], *_: object) -> dict[str, list[Candle]]:
        seen.append(set(lines))
        return {}

    monkeypatch.setattr(bar_rounds, "_latest", latest)
    for minutes in (5, 10):
        bar_rounds._intraday(live, broker, "LSE", at + timedelta(minutes=minutes), [])  # type: ignore[arg-type]
    assert seen == [{"VUAG"}, {"VUAG"}]  # BARE is never decided on
    said = [n.words for n in running_notes.notes(tmp_path) if n.what == "unquoted LSE"]
    assert len(said) == 1 and "BARE" in said[0] and "VUAG" not in said[0], said


def test_a_five_minute_round_names_each_line_with_no_fresh_bar_and_one_that_judged_none_is_a_fault(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    desk, open_ = _desk(tmp_path)[0], venues.hours("LSE", MON.date()).open
    pool = (YARDSTICK, Line("A", "LSE", "GBP", 1), Line("B", "LSE", "GBP", 1))
    monkeypatch.setattr(intraday, "ZOO_RULES", {"zoo_flip": _Flip})
    monkeypatch.setattr(intraday, "zoo_lines", lambda: pool)
    monkeypatch.setattr(intraday, "today", lambda *_: [])
    fresh: dict[str, list[Candle]] = {"VUAG": [Mock(close=Decimal(40))]}
    monkeypatch.setattr(bar_rounds, "_latest", lambda *_: fresh)

    def told() -> list[str]:
        return [n.words for n in running_notes.notes(tmp_path) if n.what.startswith("trouble")]

    bar_rounds._rule_round(desk, Mock(), "LSE", open_, "zoo_flip", _Flip, [])  # before a bar ends
    assert running_notes.notes(tmp_path) == ()
    bar_rounds._rule_round(desk, Mock(), "LSE", open_ + timedelta(minutes=5), "zoo_flip", _Flip, [])
    kept = running_notes.notes(tmp_path)
    assert len(kept) == 1 and kept[0].what.startswith("zoo counts")  # never sent at each bar
    assert "due 3, judged 1, no fresh bar: A, B" in kept[0].words and not told()
    assert bar_rounds.zoo_hour(tmp_path, open_ + timedelta(minutes=6)) == ""
    fresh.clear()
    for minutes in (10, 15):
        bar_rounds._rule_round(
            desk, Mock(), "LSE", open_ + timedelta(minutes=minutes), "zoo_flip", _Flip, []
        )
    assert len(told()) == 1 and "judged none of its 3 lines" in told()[0]


@pytest.mark.parametrize("zoo", [False, True])
def test_a_five_minute_buy_on_a_line_whose_trade_is_not_known_is_refused_at_the_gate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, zoo: bool
) -> None:
    """RB-388: the desk's rule and the zoo's alike, the line's saved daily bars showing no trade."""
    desk, today = _desk(tmp_path)[0], MON.date()
    open_ = venues.hours("LSE", today).open
    kill.drill(tmp_path, open_)
    broker = Pretend({YARDSTICK: [Bar(today, *(Decimal(40),) * 4, 1)]}, {})
    broker.open(today)
    if zoo:
        monkeypatch.setattr(intraday, "ZOO_RULES", {"zoo_flip": _Flip})
    archive, parked = desk.held(today)
    still = {ln: tuple(replace(b, volume=0) for b in bars) for ln, bars in archive.items()}
    live = replace(desk, zoo=zoo, rules={} if zoo else {"flip": _Flip})
    idle = replace(live, held=lambda _: (still, parked))
    at = open_ + timedelta(minutes=5)
    bar_rounds._intraday(idle, broker, "LSE", at, [])  # type: ignore[arg-type]
    assert book.positions(tmp_path) == {}
    assert "1% of the" in running_notes.notes(tmp_path)[-1].words
    bar_rounds._intraday(live, broker, "LSE", at, [])  # type: ignore[arg-type]
    assert book.positions(tmp_path)["VUAG"] >= 1  #: the same bar, its trade known


OPEN = venues.hours("LSE", MON.date()).open


def _minutes(first: datetime, count: int) -> tuple[Timed, ...]:
    price = (Decimal(40),) * 4
    return tuple(Timed("1m", first + n * live.MINUTE, *price, 1) for n in range(count))


class _Round:
    """A round of _Flip on the yardstick at `start` after the open: the store holds its bars up to
    ten minutes past it, as the keeper last left them; the broker's answer takes `slow`."""

    def __init__(
        self, tmp: Path, monkeypatch: pytest.MonkeyPatch, start: float, slow: float = 4
    ) -> None:
        monkeypatch.setattr(intraday, "ZOO_RULES", {})
        self.root, self.hot, self.slow = tmp, tmp / "late.db", timedelta(seconds=slow)
        self.time = self.start = OPEN + timedelta(seconds=start)
        self.asked: list[datetime] = []
        self.refuse, self.gap = "", -1
        with bars.writing(self.hot, bars.Source.IBKR) as kept:
            kept.timed(YARDSTICK, "1m", _minutes(OPEN, 10))
            kept.five(
                YARDSTICK, [Five(OPEN + n * live.BAR, *(Decimal(40),) * 4, 5) for n in (0, 1)]
            )
        kill.drill(tmp, OPEN)
        self.broker = Pretend({YARDSTICK: [Bar(MON.date(), *(Decimal(40),) * 4, 1)]}, {})
        self.broker.open(MON.date())
        fresh = partial(
            keeper_live.asked_for_round,
            self.hot,
            ask=self._ask,
            clock=lambda: self.time,
            pause=lambda seconds: self._pass(timedelta(seconds=seconds)),
        )
        self.desk = replace(_desk(tmp)[0], hot=self.hot, rules={"flip": _Flip}, fresh=fresh)
        self.desk = replace(self.desk, clock=lambda: self.time)

    def _pass(self, time: timedelta) -> None:
        self.time += time

    def _ask(self, line: Line, when: datetime) -> tuple[Timed, ...]:
        self.asked.append(when)
        self._pass(self.slow)
        if self.refuse:
            raise ValueError(f"162 for {line.symbol}: {self.refuse}")
        first = OPEN + timedelta(minutes=10)
        given = _minutes(first, (when - first) // live.MINUTE)
        return tuple(b for b in given if b.start.minute != self.gap)

    def judged(self) -> list[str]:
        """The round made; the bar each order of the ledger was decided on."""
        bar_rounds._intraday(self.desk, self.broker, "LSE", self.start, [])  # type: ignore[arg-type]
        return [f.order_id.split("-")[-1] for f in book.fills(self.root)]

    def said(self) -> list[str]:
        return [n.words for n in running_notes.notes(self.root) if "counts" in n.what]


NONE_FRESH = "flip: due 1, judged 0, no fresh bar: VUAG."


def test_a_round_asks_for_the_bar_the_keeper_has_not_landed_and_judges_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RB-371: the keeper had asked at 09:12, the round came at 09:17:06 and needed the bar that
    ended at 09:15. Without the ask it judges none, as on 21 December."""
    late = _Round(tmp_path, monkeypatch, start=17 * 60 + 6)
    asks, late.desk = late.desk, replace(late.desk, fresh=None)
    assert late.judged() == [] and late.said() == [NONE_FRESH]
    late.desk = asks
    assert late.judged() == ["0810B"] and len(late.asked) == 1
    assert late.judged() == ["0810B"] and len(late.asked) == 1  # held now: not asked again
    assert late.said() == [NONE_FRESH]


@pytest.mark.parametrize("fault", ["refused", "a minute missing", "locked"])
def test_a_line_not_given_its_bar_is_left_out_with_the_reason_and_never_traded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    late = _Round(tmp_path, monkeypatch, start=17 * 60 + 6)
    late.refuse = "another address holds the session" if fault == "refused" else ""
    late.gap = 12 if fault == "a minute missing" else -1
    if fault == "locked":
        busy = Mock(side_effect=bars.NoRound("held by the roll"))
        monkeypatch.setattr(keeper_live, "_asked", busy)
    assert late.judged() == [] and late.said()[-1] == NONE_FRESH
    why = {"refused": "Not given: VUAG: ValueError: 162", "locked": "Not given: NoRound: held by"}
    assert fault not in why or late.said()[0].startswith(why[fault])


def test_a_bar_the_wait_made_old_is_not_judged_as_fresh(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Asked at 08:19:50 and answered at 08:20:05: the bar given ended at 08:15, and another has
    ended since."""
    late = _Round(tmp_path, monkeypatch, start=19 * 60 + 50, slow=15)
    assert late.judged() == [] and late.said() == [NONE_FRESH]


def test_a_bar_that_ended_seconds_ago_is_let_settle_and_a_forming_one_is_never_folded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    late = _Round(tmp_path, monkeypatch, start=15 * 60 + 1)
    assert late.judged() == ["0810B"]
    assert late.asked == [OPEN + timedelta(minutes=15) + keeper_live.STRAGGLE]
    late.time = late.start = OPEN + timedelta(minutes=18)
    assert bars.five(late.hot, YARDSTICK, OPEN, late.time)[-1].start == OPEN + timedelta(minutes=10)


def test_nothing_is_asked_before_the_first_bar_ends_or_once_the_last_is_old(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    late = _Round(tmp_path, monkeypatch, start=4 * 60)
    close = venues.hours("LSE", MON.date()).close
    for moment in (OPEN + timedelta(minutes=4), close):
        assert bar_rounds._owed(late.desk, "LSE", moment) == []
    assert bar_rounds._owed(late.desk, "LSE", close - live.MINUTE) == [YARDSTICK]
    assert late.judged() == [] and late.asked == []


def test_only_the_real_desk_asks_for_a_rounds_bars(tmp_path: Path) -> None:
    desk = _desk(tmp_path)[0]
    assert desk.fresh is None and command._desk(tmp_path, desk.post, tmp_path).fresh is not None


@pytest.mark.parametrize("shuts", ["before judging", "before the order"])
def test_a_round_whose_market_closed_while_it_waited_sends_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, shuts: str
) -> None:
    """The step began ten seconds before the close; the other market's wait, or the judging
    itself, carried it past. The final bar is held and the rule wants to buy on it."""
    close = venues.hours("LSE", MON.date()).close
    late = _Round(tmp_path, monkeypatch, start=(close - OPEN).total_seconds() - 10)
    with bars.writing(late.hot, bars.Source.IBKR) as kept:
        fives = [Five(OPEN + n * live.BAR, *(Decimal(40),) * 4, 5) for n in range(102)]
        kept.five(YARDSTICK, fives if shuts == "before judging" else fives[:-1])

    class _In(_Flip):
        def step(self, bar: Candle, holding: bool) -> bool:  # noqa: ARG002
            late.time = close + timedelta(seconds=6)
            return True

    late.time = close + timedelta(seconds=6) if shuts == "before judging" else late.start
    late.desk = replace(late.desk, rules={"in": _In})
    assert late.judged() == []
    assert "shut" in running_notes.notes(tmp_path)[-1].words and late.asked == []


def test_a_half_days_early_close_ends_the_rounds(tmp_path: Path) -> None:
    eve = datetime(2026, 12, 24, 12, 30, tzinfo=UTC)
    for venue, close in (("LSE", eve), ("US", eve.replace(hour=18, minute=0))):
        for at, trading in ((close - timedelta(seconds=1), True), (close, False)):
            desk = replace(_desk(tmp_path)[0], clock=lambda at=at: at)  # type: ignore[misc]
            assert bar_rounds._trading(desk, venue, eve - timedelta(hours=1)) is trading


def test_two_jobs_noting_the_minutes_they_are_owed_lose_neither(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The keeper's round notes A while the intraday round notes B between A's read and write."""
    hot, read, begun = tmp_path / "hot.db", keeper_live._owed, list[Thread]()

    def refused(line: Line, _when: datetime) -> tuple[Timed, ...]:
        raise ValueError(f"162 for {line.symbol}")

    def noted(symbol: str) -> None:
        keeper_live._asked(hot, [Line(symbol, "LSE", "GBP", 1)], MON, refused)

    def owed(path: Path) -> list[str]:
        held = read(path)
        if not begun:
            begun.append(Thread(target=noted, args=("B",)))
            begun[0].start()
            begun[0].join(1)
        return held

    monkeypatch.setattr(keeper_live, "_owed", owed)
    noted("A")
    begun[0].join(10)
    assert sorted(read(hot)) == ["A", "B"]
