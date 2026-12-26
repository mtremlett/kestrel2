"""Tests for lab/hand_signals.py: his read-only hand signals, on synthetic daily bars."""

from __future__ import annotations

import ast
import importlib.util
import json
import re
import tomllib
from dataclasses import astuple, replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, localcontext
from pathlib import Path
from typing import Any
from unittest.mock import Mock

import pytest

from desk import bars, intraday, messenger
from desk.spans import Timed
from desk.store import Bar
from desk.strategy import ARITHMETIC
from lab import hand_signals, universe
from lab.hand_signals import Event

LINE = universe.WATCHLIST[0]  #: 3LGO, a three times line by the instrument master
RULE = "breakout_20_10"
LATE = datetime(2026, 6, 1, 20, tzinfo=UTC)  #: after every fixture bar has closed
FIRST = date(2026, 1, 5)


def _bar(n: int, open_: str, high: str, low: str, close: str) -> Bar:
    o, h, lo, c = map(Decimal, (open_, high, low, close))
    return Bar(FIRST + timedelta(n), o, h, lo, c, 0)


#: Thirty quiet days (each 9 to 11, a true range of 2), then a close of 12 over the 20-day high
#: (bar 30), a run through TP1 (31), a wide fall the trail must not follow down (32), a run
#: through TP2 (33), and a bar under the lifted trail (34).
SERIES = [_bar(n, "10", "11", "9", "10") for n in range(30)] + [
    _bar(30, "10", "12.5", "10", "12"),
    _bar(31, "12", "16.5", "12", "16"),
    _bar(32, "16", "16", "11", "15"),
    _bar(33, "15", "21", "15", "20.5"),
    _bar(34, "18", "18", "13", "13.5"),
]


def test_a_day_opening_under_the_trail_is_stopped_at_its_open_not_the_trail() -> None:
    gapped = [*SERIES[:33], _bar(33, "9", "9.5", "8.5", "9")]
    (stop,) = [s for s in _newest(LINE, gapped, LATE) if s.rule == RULE]
    assert stop.event is Event.STOP
    assert stop.price == Decimal("9"), "a day opening under the trail is sold at its open"
    dips = [*SERIES[:33], _bar(33, "15", "15.5", "10", "10.5")]
    (held,) = [s for s in _newest(LINE, dips, LATE) if s.rule == RULE]
    assert (held.event, held.price) == (Event.STOP, held.trail)


def _hours(given: list[Bar]) -> list[Timed]:
    hour = datetime(2026, 3, 2, tzinfo=UTC)  #: a Monday's first hour, then one bar an hour
    return [Timed("1h", hour + timedelta(hours=n), *astuple(b)[1:]) for n, b in enumerate(given)]


def _choose(home: Path, rules: dict[str, str | None]) -> None:
    """A choice file as `lab.hand_choice` writes it: each named line's rule, and its words."""
    rows = [
        {"line": s, "rule": r, "words": f"{s}: {r}", "corrected": 0.48} for s, r in rules.items()
    ]
    (home / hand_signals.CHOICE).write_text(json.dumps({"lines": rows}), encoding="utf-8")


def _newest(*given: Any) -> tuple[hand_signals.Signal, ...]:
    return hand_signals.newest(*given).signals


def _signals(*given: Any) -> tuple[hand_signals.Signal, ...]:
    return hand_signals.signals(*given).signals


def _mine(signals: tuple[hand_signals.Signal, ...]) -> list[tuple[Event, date]]:
    return [(s.event, s.day) for s in signals if s.rule == RULE]


def _bought(symbol: str, sign: str, rule: str) -> str:
    """The BUY line of SERIES' breakout (bar 30): its price, first stop, TP1-3 and rule."""
    held = zip(("stop", "TP1", "TP2", "TP3"), ("7.95", "16.05", "20.10", "24.15"), strict=True)
    return " ".join((f"BUY  {symbol} {sign}12.00", *(f"{w} {sign}{p}" for w, p in held), rule))


def test_a_buy_names_its_stop_and_three_targets_by_its_atr() -> None:
    (buy,) = [s for s in _newest(LINE, SERIES[:31], LATE) if s.rule == RULE]
    #: ATR(20) at the buy: nineteen ranges of 2 and the breakout's 2.5, so 2.025; R = 2 x 2.025
    assert (buy.event, buy.day, buy.bought) == (Event.BUY, SERIES[30].day, SERIES[30].day)
    assert (buy.levels.entry, buy.levels.stop, buy.trail) == (
        Decimal(12),
        Decimal("7.95"),
        Decimal("7.95"),
    )
    assert buy.levels.targets == (Decimal("16.05"), Decimal("20.10"), Decimal("24.15"))
    assert buy.name == f"hand 3LGO {RULE} {SERIES[30].day} BUY"


def test_a_buy_signal_names_its_stop_three_targets_and_its_rule(tmp_path: Path) -> None:
    """His 11 Dec (O239's one line grown): a BUY says its stop, TP1-3 and rule; each told once."""
    (buy,) = [s for s in _newest(LINE, SERIES[:31], LATE) if s.rule == RULE]
    vuag = next(ln for ln in universe.WATCHLIST if ln.symbol == "VUAG")
    levels = hand_signals.Levels(Decimal(100), Decimal(96))
    fired = [replace(buy, line=vuag, levels=levels, price=Decimal(100))]
    post = Mock(side_effect=[7])
    assert hand_signals.tell(tmp_path, LATE, fired, post) == 1
    (said,) = [call.args[0] for call in post.call_args_list]
    assert (
        said.splitlines()[1]
        == f"BUY  VUAG £100.00 stop £96.00 TP1 £104.00 TP2 £108.00 TP3 £112.00 {RULE}"
    )
    assert hand_signals.tell(tmp_path, LATE + timedelta(hours=1), fired, post) == 0  #: told once


def test_a_signal_says_itself_in_three_short_lines_with_its_bar_moment() -> None:
    """rungs-hand-short's ticked check, its form now his 11 Dec line: of the day or the hour."""
    every = {s.said for s in [*_signals(LINE, SERIES), *_signals(LINE, _hours(SERIES))]}
    tp1, sold = f"TP1  3LGO £16.05 {RULE}", f"SELL 3LGO £13.64 {RULE}"
    assert every >= {_bought("3LGO", "£", RULE), tp1, sold}


def test_a_round_sends_one_message_one_line_per_ticker_sell_winning(tmp_path: Path) -> None:
    (buy,) = [s for s in _newest(LINE, SERIES[:31], LATE) if s.rule == RULE]
    other = universe.WATCHLIST[1]
    fired = [
        *(replace(buy, rule=r) for r in hand_signals.TREND_RULES[:3]),  #: three rules, one line
        replace(buy, line=other),
        replace(buy, line=other, rule="ema_9_21", event=Event.SELL, price=Decimal("1.729")),
    ]
    post = Mock(side_effect=[7])
    assert hand_signals.tell(tmp_path, LATE, fired, post) == len(fired)
    (said,) = [call.args[0] for call in post.call_args_list]
    bought, sold = _bought(LINE.symbol, "£", "supertrend_10_3"), f"SELL {other.symbol} $1.73"
    assert said == f"🧪 Signals 21:00\n{bought}\n{sold} ema_9_21"
    assert not re.search(r"zoo|bar|\dx", said, re.IGNORECASE)
    assert hand_signals.tell(tmp_path, LATE + timedelta(hours=1), fired, post) == 0  #: told once


def test_a_rising_high_lifts_the_chandelier_and_a_fall_never_lowers_it() -> None:
    with localcontext(ARITHMETIC):
        lifted = Decimal("16.5") - 3 * Decimal(47) / 22  #: highest high less 3 x ATR(22)
    (tp1,) = [s for s in _newest(LINE, SERIES[:32], LATE) if s.rule == RULE]
    assert (tp1.event, tp1.trail) == (Event.TP1, lifted)
    #: bar 32's range of 5 widens the ATR, so its own trail would be 16.5 - 150/22, about 9.68:
    #: not taken, so a low of 10 the next day is under the trail held at about 10.09
    assert not [s for s in _newest(LINE, SERIES[:33], LATE) if s.rule == RULE]
    dips = [*SERIES[:33], _bar(33, "15", "15.5", "10", "10.5")]
    (stop,) = [s for s in _newest(LINE, dips, LATE) if s.rule == RULE]
    assert (stop.event, stop.trail) == (Event.STOP, lifted)


def test_each_target_and_the_stop_is_said_once_on_its_own_bar() -> None:
    days = [b.day for b in SERIES]
    assert _mine(_signals(LINE, SERIES)) == [
        (Event.BUY, days[30]),
        (Event.TP1, days[31]),
        (Event.TP2, days[33]),
        (Event.STOP, days[34]),
    ]
    #: the newest bar's events only: the stop, never the old buy or targets again
    assert _mine(_newest(LINE, SERIES, LATE)) == [(Event.STOP, days[34])]


def test_a_bar_not_yet_finished_says_nothing() -> None:
    monday = date(2026, 3, 2)
    shifted = [replace(b, day=monday - timedelta(30 - n)) for n, b in enumerate(SERIES[:31])]
    morning = datetime(2026, 3, 2, 10, tzinfo=UTC)
    evening = datetime(2026, 3, 2, 17, tzinfo=UTC)
    assert not _mine(_newest(LINE, shifted, morning))
    assert _mine(_newest(LINE, shifted, evening)) == [(Event.BUY, monday)]


def test_the_first_stop_reads_its_own_atr_window_and_no_unrun_study_is_kept(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    #: the stop-rule study was never run (rungs-stop-study-unrun-go): its window is the signals' own
    assert hand_signals.STOP_WINDOW == 20 and importlib.util.find_spec("lab.stop_rules") is None
    monkeypatch.setattr(hand_signals, "STOP_WINDOW", 10)
    (buy,) = [s for s in _newest(LINE, SERIES[:31], LATE) if s.rule == RULE]
    assert buy.levels.stop != Decimal("7.95"), "a shorter window moves the first stop"


DOORS = {f"desk.{m}" for m in ("broker", "orders", "book", "placing", "paper")}


def test_it_imports_no_broker_order_book_or_placing_module() -> None:
    tree = ast.parse(Path(hand_signals.__file__).read_text(encoding="utf-8"))
    froms = [n for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
    named = {a.name for n in froms for a in n.names}
    named |= {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    assert not named & {"broker", "orders", "book", "placing", "paper", "desk.broker"}
    reached = {(n.module, a.name) for n in froms if n.module in DOORS for a in n.names}
    assert reached <= {("desk.orders", "atr")}, "of the order modules, the one ATR's figure alone"


def test_the_manifest_says_the_hand_signals_tell_the_chosen_rule_hourly_and_the_zoo() -> None:
    wall = tomllib.loads((Path(__file__).parents[2] / "manifest" / "rungs.toml").read_text("utf-8"))
    line = wall["modules"]["lab/hand_signals.py"]
    assert all(w in line for w in ("chosen rule", "hourly", "zoo")) and "daily only" not in line


def test_two_runs_send_each_event_once_and_name_a_missing_line(tmp_path: Path) -> None:
    with bars.writing(tmp_path / bars.LIVE) as opened:
        opened.days(LINE, SERIES[:32])
        opened.timed(LINE, "1h", _hours(SERIES[:32]))
    _choose(tmp_path, {LINE.symbol: RULE})
    post = Mock(side_effect=range(1, 100))
    records = tmp_path / "records"
    first = hand_signals.run(records, tmp_path, LATE, post)
    (said,) = [call.args[0] for call in post.call_args_list]  #: one round, one message
    assert said.splitlines()[0] == "🧪 Signals 21:00"
    assert f"TP1  3LGO £16.05 {RULE}" in said.splitlines()
    (told,) = [d.name.splitlines() for d in messenger.deliveries(records)]
    assert f"hand 3LGO {RULE} 1h 2026-03-03 06:00 UTC TP1" in told  #: the hour's, beside the day's
    again = hand_signals.run(records, tmp_path, LATE + timedelta(hours=1), post)
    assert post.call_count == 1
    missing = len(hand_signals.TOLD_LINES) - 1
    assert f"1 lines read, {len(told)} events sent" in first and "0 events sent" in again
    assert universe.WATCHLIST[1].symbol in first and f"{missing} lines missing" in first
    assert f"no 1h bars: {universe.WATCHLIST[1].symbol}" in first


def test_a_crashed_line_whose_stop_is_under_nothing_is_named_and_the_rest_alert(
    tmp_path: Path,
) -> None:
    #: thirty days ranging 1 to 11 (an ATR near 10), then a close of 12: a stop of 12 - 2 x ATR
    #: is under nothing, as on a 3x line after a crash; that BUY is refused and named, not raised
    crashed = [_bar(n, "10", "11", "1", "10") for n in range(30)] + [
        _bar(30, "10", "12", "10", "12")
    ]
    found = hand_signals.newest(LINE, crashed, LATE)
    (refused,) = [r for r in found.refused if r.rule == RULE]
    assert refused.day == crashed[-1].day and "not under the entry" in refused.why
    calm = universe.WATCHLIST[1]
    with bars.writing(tmp_path / bars.LIVE) as opened:
        opened.days(LINE, crashed)
        opened.days(calm, SERIES[:31])
    _choose(tmp_path, {LINE.symbol: RULE, calm.symbol: RULE})
    post = Mock(side_effect=range(1, 100))
    words = hand_signals.run(tmp_path / "records", tmp_path, LATE, post)
    (said,) = [call.args[0] for call in post.call_args_list]
    assert said.splitlines()[1:] == [_bought(calm.symbol, "$", RULE)]  #: the crashed line unsaid
    assert "2 lines read, " in words
    assert f"{LINE.symbol} {RULE}" in words and "not under the entry" in words


def test_the_9_21_cross_buys_on_the_close_it_crosses_and_not_before() -> None:
    #: thirty flat closes of 10 (the 9- and 21-day averages equal), then 10.5: the 9-day closes
    #: over the 21-day on bar 30 and stays over to bar 33; a close of 8 (bar 34) takes it under
    flat = [_bar(n, "10", "11", "9", "10") for n in range(30)]
    cross = [
        *flat,
        _bar(30, "10", "11.5", "9.5", "10.5"),
        _bar(31, "10.5", "12", "10", "11"),
        _bar(32, "11", "12.5", "10.5", "11.5"),
        _bar(33, "11.5", "12", "8.5", "9"),
        _bar(34, "9", "9.5", "7.8", "8"),
    ]
    days = [b.day for b in cross]

    def ema(given: list[Bar]) -> list[tuple[Event, date]]:
        return [(s.event, s.day) for s in _signals(LINE, given) if s.rule == "ema_9_21"]

    assert not ema(flat)  #: a bar before the cross says nothing
    assert ema(cross[:31]) == [(Event.BUY, days[30])]  #: BUY on the crossing bar's close
    assert ema(cross) == [(Event.BUY, days[30]), (Event.SELL, days[34])]  #: later bars blind


def test_an_hours_signal_never_reads_a_later_bar() -> None:
    hours = _hours(SERIES)
    closed = hours[31].start  #: the hour of bar 30 is over, bar 31's is not
    (buy,) = [s for s in _newest(LINE, hours, closed) if s.rule == RULE]
    assert (buy.event, buy.day, buy.levels.stop) == (Event.BUY, hours[30].start, Decimal("7.95"))
    assert buy.price == Decimal(12) and " 1h 2026-03-03 06:00 " in buy.name
    assert not _mine(_newest(LINE, hours, closed - timedelta(minutes=1)))  #: bar 30 not shut
    #: B3: what is said up to an hour is the same with and without the bars after it
    assert _newest(LINE, hours, closed) == _newest(LINE, hours[:31], closed)
    told = [s for s in _signals(LINE, hours) if s.day <= hours[30].start]
    assert told == list(_signals(LINE, hours[:31]))


def test_a_line_is_told_only_its_chosen_rules_events(tmp_path: Path) -> None:
    other = universe.WATCHLIST[1]
    unchosen = {s.rule for s in _newest(LINE, SERIES[:31], LATE)}
    assert RULE in unchosen and len(unchosen) > 1  #: unchosen, more than one rule buys on bar 30
    survivor = hand_signals.Chosen(("donchian_channel_breakout",), "NOT proven")  #: an EPON rule's
    assert [s.event for s in _signals(LINE, SERIES, survivor)][:2] == [Event.BUY, Event.TP1]
    with bars.writing(tmp_path / bars.LIVE) as opened:
        opened.days(LINE, SERIES[:31])
        opened.days(other, SERIES[:31])
    _choose(tmp_path, {LINE.symbol: RULE, other.symbol: None})
    post = Mock(side_effect=range(1, 100))
    words = hand_signals.run(tmp_path / "records", tmp_path, LATE, post)
    (told,) = [d.name.splitlines() for d in messenger.deliveries(tmp_path / "records")]
    rules = {n.split()[2] for n in told if n.split()[1] == LINE.symbol}
    assert {r for r in rules if not r.startswith("zoo_")} == {RULE}  #: its chosen rule alone
    assert _bought(LINE.symbol, "£", RULE) in post.call_args.args[0].splitlines()
    assert f"no chosen rule: {other.symbol} " in words


def test_a_chosen_lines_zoo_events_are_each_told_once(tmp_path: Path) -> None:
    with bars.writing(tmp_path / bars.LIVE) as opened:
        opened.days(LINE, SERIES[:31])
    _choose(tmp_path, {LINE.symbol: RULE})
    hand_signals.run(tmp_path / "records", tmp_path, LATE, Mock(side_effect=range(1, 100)))
    (told,) = [d.name.splitlines() for d in messenger.deliveries(tmp_path / "records")]
    assert len(told) == len(set(told))  #: no line of the one delivery twice, the zoo's included
    assert any(n.split()[2].startswith("zoo_") and n.endswith("BUY") for n in told)


def test_a_zoo_buy_on_a_watched_line_with_no_chosen_rule_reaches_the_message(
    tmp_path: Path,
) -> None:
    other = universe.WATCHLIST[1]
    with bars.writing(tmp_path / bars.LIVE) as opened:
        opened.days(other, SERIES[:31])
        opened.timed(other, "1h", _hours(SERIES[:31]))
    _choose(tmp_path, {other.symbol: None})
    post = Mock(side_effect=range(1, 100))
    hand_signals.run(tmp_path / "records", tmp_path, LATE, post)
    (said,) = [call.args[0] for call in post.call_args_list]
    assert said.splitlines()[1:] == [_bought(other.symbol, "$", "zoo_breakout_20_10")]
    (told,) = [d.name.splitlines() for d in messenger.deliveries(tmp_path / "records")]
    assert f"hand {other.symbol} zoo_breakout_20_10 2026-02-04 BUY" in told  #: on the day only
    assert all(n.split()[2].startswith("zoo_") for n in told)  #: no chosen rule: the zoo's alone


def test_two_hours_finished_before_one_round_both_reach_the_message(tmp_path: Path) -> None:
    hours = _hours([*SERIES[:31], _bar(31, "12", "12.5", "11.5", "11.75")])  #: a BUY, a quiet hour
    with bars.writing(tmp_path / bars.LIVE) as opened:
        opened.timed(LINE, "1h", hours)
    _choose(tmp_path, {LINE.symbol: RULE})
    post, over = Mock(side_effect=[1]), hours[-1].start + timedelta(hours=1)
    hand_signals.run(tmp_path / "records", tmp_path, over, post)
    assert post.call_args.args[0].splitlines()[1:] == [_bought(LINE.symbol, "£", RULE)]
    #: the BUY's hour ended at hours[-1].start: told two hours on, never a minute more (a first
    #: round with nothing told before says nothing staler); a day, its newest bar alone (above)
    told = _newest(LINE, hours, over + timedelta(minutes=59))
    assert _mine(told) == [(Event.BUY, hours[30].start)]
    assert not _mine(_newest(LINE, hours, over + timedelta(hours=1)))


def test_a_zoo_line_off_the_watchlist_gets_its_zoo_rules_signal(tmp_path: Path) -> None:
    watched = {ln.symbol for ln in universe.WATCHLIST}
    off = next(ln for ln in intraday.zoo_lines() if ln.symbol not in watched)
    symbols = [ln.symbol for ln in hand_signals.TOLD_LINES]
    assert len(symbols) == len(set(symbols))  #: a line on both lists is read once
    assert set(symbols) == watched | {ln.symbol for ln in intraday.zoo_lines()}
    with bars.writing(tmp_path / bars.LIVE) as opened:
        opened.days(off, SERIES[:31])
    _choose(tmp_path, {})
    hand_signals.run(tmp_path / "records", tmp_path, LATE, Mock(side_effect=range(1, 100)))
    (told,) = [d.name.splitlines() for d in messenger.deliveries(tmp_path / "records")]
    assert f"hand {off.symbol} zoo_breakout_20_10 2026-02-04 BUY" in told  #: names the rule
