"""A round whose venue's index line is left out says its market filter read none (R-MONEY-83)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any
from unittest.mock import Mock

import pytest
from test_day_standing import BARS, ROOM, TUE, A, _In
from test_running import MON, _desk

from desk import book, day, day_zoo, intraday, restop, rounds, running_notes, trend
from desk.broker import Pretend
from desk.lines import LINES, Line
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
    """The desk's buy and the zoo's, with ISF only in the market handed beside the archive and
    under its 200-day average, are refused naming it; sent nothing, never filled."""
    monkeypatch.setattr(intraday, "ZOO_DAILY", {"zoo_in": _In})
    monkeypatch.setattr(intraday, "zoo_lines", lambda: (A,))
    closes = [*[Decimal(20)] * 199, Decimal(10)]
    market = {"ISF": tuple(Bar(TUE, c, c, c, c, 1) for c in closes)}
    broker, sent, rates = Pretend(BARS, {}), list[book.Sent](), {"GBP": Decimal(1)}
    broker.open(TUE)
    buy = [Decision("desk", "A", TUE, Action.BUY)]
    due = {"A": A}
    day._orders(
        tmp_path, broker, ROOM, TUE, None, frozenset(), buy, due, BARS, rates, sent, None, market
    )
    day_zoo._zoo(tmp_path, broker, TUE, None, {"A": A}, BARS, rates, sent, market)
    assert [(s.order_id, s.filled) for s in sent] == [
        ("20251111-desk-A", 0),
        ("20251111-zoo_in-A", 0),
    ]
    assert all("ISF, the LSE index line, closed under" in str(s.reason) for s in sent)
