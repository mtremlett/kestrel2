"""A round whose venue's index line is left out says its market filter read none (R-MONEY-83)."""

from __future__ import annotations

import csv
from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any
from unittest.mock import Mock

import pytest
from test_day_standing import BARS, ROOM, TUE, A, _In
from test_running import DIP, FLAT_, MON, _desk

from desk import book, day, day_zoo, intraday, restop, rounds, running_notes, trend
from desk.broker import Pretend
from desk.lines import LINES, Line
from desk.orders import Order
from desk.store import Bar
from desk.strategy import Action, Decision


def test_a_round_whose_index_line_is_left_out_says_its_market_filter_read_none(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """ISF with no bar of the session before is left out: the note names it as the index the
    market filter read none of; with ISF fresh nothing of the kind is said."""
    monkeypatch.setattr(day, "trade", lambda *_, **__: ())
    monkeypatch.setattr(restop, "move", lambda *_: {})
    index = next(line for line in LINES if line.symbol == trend.INDEX["LSE"])
    desk = _desk(tmp_path)[0]
    given, parked = desk.held(MON.date())
    fresh = next(iter(given.values()))  #: VUAG's bars, of the session before
    words: list[str] = []
    for series in ((), fresh):
        held = ({**given, index: series}, parked)
        one = replace(desk, held=Mock(return_value=held))
        rounds._round(one, None, "LSE", MON)  # type: ignore[arg-type]
        said = [n.words for n in running_notes.notes(one.root) if n.what == "orders LSE"]
        words.append(said[-1])
    assert "market filter read no index this round: ISF" in words[0]
    assert "market filter" not in words[1]


def test_a_round_made_again_still_refuses_a_buy_under_its_venues_index_and_never_trades_the_index(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A round again for one line hands the market filter ISF's bars beside it, never as a line to
    trade: with ISF under its 200-day average the buy is refused naming it, above it, it goes."""
    seen: list[tuple[set[str], dict[str, Sequence[Bar]]]] = []

    def trade(_: Path, archive: Mapping[Line, Sequence[Bar]], *_a: object, **kw: Any) -> tuple[()]:
        seen.append(({ln.symbol for ln in archive}, kw["market"]))
        return ()

    monkeypatch.setattr(day, "trade", trade)
    monkeypatch.setattr(restop, "move", lambda *_: {})
    index = next(line for line in LINES if line.symbol == trend.INDEX["LSE"])
    desk = _desk(tmp_path)[0]
    given, parked = desk.held(MON.date())
    one = next(ln for ln in given if ln.venue == "LSE" and ln.symbol != index.symbol)
    last_day = given[one][-1].day  #: the session before, as _fit wants it
    for last, goes in ((Decimal(10), False), (Decimal(30), True)):
        closes = [*[Decimal(20)] * 199, last]
        isf = tuple(Bar(last_day - timedelta(199 - n), c, c, c, c, 1) for n, c in enumerate(closes))
        held = ({**given, index: isf}, parked)
        again = replace(desk, held=Mock(return_value=held))
        rounds._round(again, None, "LSE", MON, only={one.symbol})  # type: ignore[arg-type]
        traded, market = seen[-1]
        assert traded == {one.symbol}
        refused = trend.refusal("order", one, given[one], market)
        assert (refused is None) is goes
        assert goes or "ISF, the LSE index line, closed under" in refused[0]  # type: ignore[index]


def test_every_buyer_of_a_round_made_again_reads_the_index_it_is_handed(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The zoo's buy, with ISF only in the market handed beside the archive and under its 200-day
    average, is refused naming it, never filled (the desk's five name no index filter: his 18
    Dec, tests/unit/test_trend.py)."""
    monkeypatch.setattr(intraday, "ZOO_DAILY", {"zoo_in": _In})
    monkeypatch.setattr(intraday, "zoo_lines", lambda: (A,))
    closes = [*[Decimal(20)] * 199, Decimal(10)]
    market = {"ISF": tuple(Bar(TUE, c, c, c, c, 1) for c in closes)}
    broker, sent, rates = Pretend(BARS, {}), list[book.Sent](), {"GBP": Decimal(1)}
    broker.open(TUE)
    day_zoo._zoo(tmp_path, broker, TUE, None, {"A": A}, BARS, rates, sent, Decimal(10_000), market)
    ((zoo, filled, why),) = [(s.order_id, s.filled, str(s.reason)) for s in sent]
    assert (zoo, filled) == ("20251111-zoo_in-A", 0)
    assert "ISF, the LSE index line, closed under" in why


def test_a_round_with_its_index_line_parked_refuses_its_buys_naming_the_index_and_still_sells(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """With ISF left out the round hands the buyers its empty market, which refuses a filtered buy
    naming ISF; the same line's sell goes, and the five's buy is never refused for it (his 18
    Dec); with ISF fresh nothing is refused."""
    seen: list[Mapping[str, Sequence[Bar]]] = []

    def trade(*_a: object, **kw: Any) -> tuple[()]:
        seen.append(kw["market"])
        return ()

    monkeypatch.setattr(day, "trade", trade)
    monkeypatch.setattr(restop, "move", lambda *_: {})
    index = next(line for line in LINES if line.symbol == trend.INDEX["LSE"])
    desk = _desk(tmp_path)[0]
    given, parked = desk.held(MON.date())
    fresh = next(iter(given.values()))
    for series in ((), fresh):
        one = replace(desk, held=Mock(return_value=({**given, index: series}, parked)))
        rounds._round(one, None, "LSE", MON)  # type: ignore[arg-type]
    broker, sent = Pretend(BARS, {}), list[book.Sent]()
    broker.open(TUE)
    book.send(tmp_path, broker, Order("20251110-desk-A", A, 1, *map(Decimal, (50, 1, 5))), ROOM)
    decided = [Decision("desk", "A", TUE, Action.SELL), Decision("desk", "A", TUE, Action.BUY)]
    rates = {"GBP": Decimal(1)}
    day._orders(
        tmp_path, broker, ROOM, TUE, None, frozenset(), decided, {"A": A}, BARS, rates, sent, None,
    )  # fmt: skip
    sold, bought = sent
    assert sold.filled == 1
    assert bought.filled == 0 and "A was sold this morning" in str(bought.reason)  #: never ISF
    empty = trend.refusal("x", A, BARS[A], trend.by_symbol(BARS, seen[0]))
    assert empty and "ISF, the LSE index line, has no fresh bars" in empty[0]
    assert seen[1]["ISF"] and trend.refusal("x", A, BARS[A], trend.by_symbol(BARS, seen[1])) is None


def test_a_due_round_records_its_pairs_and_names_each_line_left_out_with_its_reason(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A round's own counts go on the record beside its message: the lines due, the pairs decided,
    the parked line, the line with no price and the killed strategy each with its reason; the
    message to him keeps its words, and the record is never told in it."""

    def trade(*_: object, **kw: Any) -> tuple[()]:
        fault = day.Fault("AAPL", "no rate in pounds for USD, so nothing sent for it")
        kw["judged"].append(day.Judged(3, 18, (fault,), ("bollinger_pullback",)))
        return ()

    monkeypatch.setattr(day, "trade", trade)
    monkeypatch.setattr(restop, "move", lambda *_: {})
    desk = _desk(tmp_path, SMGB=DIP)[0]
    rounds._round(desk, None, "LSE", MON)  # type: ignore[arg-type]
    kept = {n.what: n.words for n in running_notes.notes(desk.root)}
    (_, name, record) = list(csv.reader((desk.root / rounds.JUDGED_ON).open(encoding="utf-8")))[1]
    assert name == "orders LSE"
    assert "3 lines due, 18 strategy and line pairs decided" in record
    assert "SMGB left out: parked by the store" in record
    assert "AAPL dropped: no rate in pounds for USD" in record
    assert "bollinger_pullback barred: killed by the ladder (KILLED)" in record
    assert "judged" not in kept["orders LSE"] and "pairs" not in kept["orders LSE"]
    assert kept["orders LSE"].startswith("London, today's orders: none sent in this round.")


def test_a_round_that_was_due_and_judged_no_line_is_told_as_a_fault_never_done(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """With every London line left out the round is told once a day as a fault and stays owed at
    the next step; with its lines back it is made. New York's round trades on beside it."""
    trade = Mock(return_value=())
    monkeypatch.setattr(day, "trade", trade)
    monkeypatch.setattr(restop, "move", lambda *_: {})
    desk = _desk(tmp_path, AAPL=FLAT_)[0]
    given, parked = desk.held(MON.date())
    gone = (given, set(parked) | {line.symbol for line in given if line.venue == "LSE"})
    for _ in range(2):
        rounds._round(replace(desk, held=Mock(return_value=gone)), None, "LSE", MON)  # type: ignore[arg-type]
        said = [n.what for n in running_notes.notes(desk.root)]
        assert said.count("trouble no line judged LSE") == 1 and "orders LSE" not in said
    rounds._round(replace(desk, held=Mock(return_value=gone)), None, "US", MON)  # type: ignore[arg-type]
    assert "orders US" in [n.what for n in running_notes.notes(desk.root)]
    assert "AAPL" in {line.symbol for line in trade.call_args.args[1]}
    rounds._round(replace(desk, held=Mock(return_value=(given, parked))), None, "LSE", MON)  # type: ignore[arg-type]
    assert "orders LSE" in [n.what for n in running_notes.notes(desk.root)]
