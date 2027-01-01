"""The ladder's first set: every published rule on every line through every rung built, each
answer kept with its reason and its count of trials; a run stopped anywhere takes up again."""

from __future__ import annotations

import json
import sys
from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from test_lab_reproduce import AT_CLOSE, _figure
from test_lab_reproduce import _bars as _author
from test_lab_rung import _walk
from test_orders import FIXED

from desk import command, keeper, orders, orders_parts, orders_size, orders_stop
from desk.command import CAPITAL, POUND
from desk.lines import LINES, REFERENCE, Line
from desk.orders import Settings
from desk.store import Bar
from lab import (
    cell,
    deflated,
    folds,
    ladder,
    ladder_kept,
    ladder_parts,
    ladder_sets,
    market,
    published,
    reproduce,
    rung,
    rung_ci,
    rung_costs,
    rung_cpcv,
    rung_liquidity,
    rung_regimes,
    shuffle,
    stress,
    tape,
    trials,
    verdict,
    weather,
)
from lab.batch import Bars
from lab.bills import RATE_LINE
from lab.cell import Cell
from lab.reproduce import Fill
from lab.rung import Answer

(SPY,) = (line for line in REFERENCE if line.symbol == "SPY")
VUSA, ISF, AAPL = (
    next(line for line in LINES if line.symbol == s) for s in ("VUSA", "ISF", "AAPL")
)
#: a breakout that goes on rising, planted from 2010 to past the window's end; and none; each a
#: deep line of a million shares a day, so the liquidity rung reads a market the desk can trade
EDGE, NOISE = (
    tuple(replace(bar, volume=1_000_000) for bar in _walk(seed, push, push, days=3100))
    for seed, push in ((1, 0.012), (2, 0))
)
#: the bills line at nothing a year over every fixture's months: rung 3 clears it (R-MONEY-65)
NIL = Decimal(0)
BILLS = tuple(
    Bar(date(y, m, 1), NIL, NIL, NIL, NIL, 0) for y in range(1990, 2031) for m in range(1, 13)
)
ROOM = Settings(CAPITAL)
RULES = ("breakout_20_10", "bollinger_pullback")
ISF_START = NOISE[0].day


@pytest.fixture
def eased_off(monkeypatch: pytest.MonkeyPatch) -> None:
    """The off assertions of these tests: the ladder's easing switch is set off, not assumed."""
    monkeypatch.setattr(verdict, "EASED", False)


#: each cell's share among its shuffles, by everything it is worked out from: kept for the process
SHARES: dict[tuple[object, ...], Decimal] = {}


@pytest.fixture(autouse=True)
def shares_once(monkeypatch: pytest.MonkeyPatch) -> None:
    """THE PROOF ONCE (pattern 34): a cell's hundred shuffles, nine tenths of a ladder test, are run
    once for the tests that judge that very cell again; a file that imports this fixture shares
    them. Anything they read that moves, a cost figure too, runs them again. They are proved the
    same from run to run in test_lab_shuffle, which keeps nothing here."""
    real = shuffle.share

    def share(c: Cell, bars: Sequence[Bar], room: Settings, rates: Any, made: Any) -> Decimal:
        homes = (orders, orders_parts, orders_size, orders_stop)
        costs = [repr({k: v for k, v in vars(home).items() if k.isupper()}) for home in homes]
        paid = () if c.line.currency == "GBP" else tuple(sorted(rates.items()))
        at = (c, cell._data_version(bars), repr(room), paid, repr(made), *costs, shuffle._t)
        if at not in SHARES:
            SHARES[at] = real(c, bars, room, rates, made)
        return SHARES[at]

    monkeypatch.setattr(shuffle, "share", share)


#: the pot the fixture worlds' figures were calibrated and pinned on (B5), whatever the desk's
POT, HIS_POT = Decimal(10_000), Decimal(234_000)


def at_capital(monkeypatch: pytest.MonkeyPatch, pounds: Decimal) -> None:
    """Every desk and lab module bound to the desk's one CAPITAL sizes on `pounds` instead."""
    bound = [
        module
        for name, module in list(sys.modules.items())
        if name.split(".")[0] in ("desk", "lab")
        and getattr(module, "CAPITAL", None) is command.CAPITAL
    ]
    for module in bound:
        monkeypatch.setattr(module, "CAPITAL", pounds)


@pytest.fixture
def calibrated_pot(monkeypatch: pytest.MonkeyPatch) -> None:
    """A world whose pinned figures were calibrated on POT is sized on it, not on the desk's."""
    at_capital(monkeypatch, POT)


#: The costs a calibrated world's figures were worked at (13 Nov to 5 Dec): 0.05% a side spread
#: and slippage, and IBKR's fixed London plan (test_orders.FIXED). Like POT, such a world is
#: judged at them whatever the desk's, so its pinned verdict still shows a drift in the judge;
#: the desk's own rates and fees are held by the planted edges below and the rung's own tests.
CALIBRATED_RATE = Decimal("0.0005")
RATES = ("PLAIN_RATE", "US_RATE", "HALF_SPREAD", "SLIPPAGE")
CALIBRATED_COSTS = {**dict.fromkeys(RATES, CALIBRATED_RATE), "READ_COST": {}, "FEES": FIXED}


@pytest.fixture
def calibrated_costs(monkeypatch: pytest.MonkeyPatch) -> None:
    """A world whose pinned figures were worked at CALIBRATED_COSTS is judged at them."""
    rated(monkeypatch, CALIBRATED_COSTS)


def at_rates(monkeypatch: pytest.MonkeyPatch, times: int) -> None:
    """The desk's spread, slippage and measured floors, from their one home (A4), `times` over."""
    read = {name: str(Decimal(cost) * times) for name, cost in orders_parts.READ_COST.items()}
    rates = {name: getattr(orders_parts, name) * times for name in RATES}
    rated(monkeypatch, {**rates, "READ_COST": read})


def rated(monkeypatch: pytest.MonkeyPatch, rates: Mapping[str, object]) -> None:
    """The cost figures given by name, in their one home and where the orders read them."""
    for module in (orders, orders_parts):
        for name, rate in rates.items():
            monkeypatch.setattr(module, name, rate, raising=module is orders_parts)


def _set(*lines: Line) -> list[Cell]:
    return [Cell("breakout_20_10", line, ladder.START, ladder.END) for line in lines]


def _door(book: Mapping[Line, Sequence[Bar]]) -> Bars:
    """The book's bars, the bills line's at nothing unless it holds its own; a line it does not
    hold is refused as the keeper's door refuses it."""
    book = {RATE_LINE: BILLS, **book}

    def bars(line: Line) -> Sequence[Bar]:
        if line not in book:
            raise keeper.Stale(f"{line.symbol}: no bars are held")
        return book[line]

    return bars


def _file(home: Path) -> Path:
    return home / "ladder" / "set1.jsonl"


def _rows(home: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in _file(home).read_text().splitlines()]


@pytest.mark.usefixtures(
    "eased_off"
)  #: its want is the off ladder's own answers, not the graded ones
def test_each_cell_is_judged_on_every_rung_and_kept_with_its_reasons_and_trials(
    tmp_path: Path,
) -> None:
    book, todo = {VUSA: EDGE, ISF: NOISE}, _set(VUSA, ISF)
    said = ladder.run(tmp_path, _door(book), {}, todo)
    assert said.startswith("ladder set 1: 2 cells") and "\n" not in said
    assert "against 2 trials: 2 judged now, 0 kept from before, 0 could not" in said
    assert "PASS 0, DOUBT 0, THIN 1, FAIL 1, FAULT 0; 0 with no verdict, a named" in said
    won, lost = _rows(tmp_path)
    #: each rung's answer is that rung's own, the two cells alone among two trials (a fold is
    #: no trial), the folds the rule's years pooled over its lines, priced from the desk's one
    #: capital and set beside its venue's market; and the window judged begins at the line's
    #: first bar, so a yearly figure is of years it had bars in
    own = Cell("breakout_20_10", VUSA, EDGE[0].day, ladder.END)
    verdict = rung.judge(cell.run(own, EDGE), EDGE, ROOM, {})
    (one,) = deflated.judge([verdict], 1)
    assert won["from"] == "2010-01-01" and f"of {one.yearly:.2f};" in won["rungs"]["yearly"][1]
    want = {name: answer.name for name, answer in one.rungs.items()} | {
        "folds": folds.pool(
            [(own, EDGE), (Cell(own.strategy, ISF, ISF_START, own.end), NOISE)], ROOM, {}
        ).answer.name,
        "market": market.judge(verdict, EDGE, ISF, NOISE, {}).answer.name,
        "ci": rung_ci.judge(verdict.gains).name,
        "stress": stress.judge(own, EDGE, ROOM, {}).judged()[0].name,
        "costs": rung_costs.judge(verdict).answer.name,
        "cpcv": rung_cpcv.judge(verdict).answer.name,
        "regime": rung_regimes.by_weather(
            verdict.key.rung(rung_regimes.__name__), verdict.trades, weather.trend(EDGE), ()
        ).answer.name,
        "regimes": rung_regimes.RUNG.judge(verdict)[0].name,
        "liquidity": rung_liquidity.RUNG.judge(verdict, EDGE, {})[0].name,
        "shuffle": "THIN",  #: run last, and only on a trial that passed all before it
        "plateau": "PASS",  #: L17: the breakout carries no settings, NOT APPLICABLE
        "reproduce": "PASS",  #: no author's figure: the same verdict on a re-run
    }
    assert {name: answer for name, (answer, _) in won["rungs"].items()} == want
    assert (won["trials"], one.luck.trials, won["trades"]) == (2, 2, len(verdict.trades))
    assert f"{verdict.t:.2f} standard errors above" in won["rungs"]["first"][1]
    assert "times 2 trials" in won["rungs"]["luck"][1] and all(w for _, w in won["rungs"].values())
    #: the planted edge passes every rung but its worst fold, too thin to say: so the one
    #: verdict, over every named rung, is THIN. The noise fails; no rung is left in silence.
    assert want == dict.fromkeys(want, "PASS") | {
        "folds": "THIN",
        "regime": "THIN",
        "shuffle": "THIN",
    }
    assert (won["answer"], won["every"], lost["answer"]) == ("THIN", False, "FAIL")
    assert list(lost["rungs"]) == ["first"] and "market" in lost["unrun"], "stopped at the first"
    assert won["unrun"] == {}  #: no rung module is off the path
    assert won["rungs"]["reproduce"][1].startswith("no author's figure: judged on determinism")
    assert won["rungs"]["plateau"][1].startswith("NOT APPLICABLE: breakout_20_10")
    assert 0 <= won["drawdown"]["median"] <= won["drawdown"]["p95"] < 1, "measured, never gated"


@pytest.mark.parametrize("times", [1, 2], ids=["the desk's rates", "doubled"])
def test_the_planted_edges_hold_at_doubled_cost_rates(
    times: int, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Sixteen lines with the edge planted in the last 2,400 days of each: a line alone makes
    two or three trades a year, too few to be heard, and the rule's sixteen together make over
    thirty. So the fold of each of the five years PASSES, and the one answer is every line's,
    at the desk's rates and at twice them. VUAG is judged on its proxy SPY's bars, so SPY
    carries the edge too: on noise it failed at the first rung once the rates rose."""
    at_rates(monkeypatch, times)
    names = "3LGO 2MU SMGB IITU VHYG 5QQQ ISF VUSA SGLN VUAG EQQQ IB1T AAPL TSLA NVDA AMD".split()
    lines = [next(line for line in LINES if line.symbol == name) for name in names]
    walks = {
        line: _walk(n, 0.012, 0.012, days=3100)[-2400:] for n, line in enumerate([*lines, SPY], 1)
    }
    pounds = {bar.day: Decimal("0.8") for bar in EDGE}
    ladder.run(tmp_path, _door(walks), pounds, _set(*lines))
    rows = _rows(tmp_path)
    assert [row["cell"][1] for row in rows] == list(names) and not [r for r in rows if "error" in r]
    folded = {tuple(row["rungs"]["folds"]) for row in rows}
    assert len(folded) == 1 and next(iter(folded))[0] == "PASS", folded
    assert (
        "worst of 5 yearly folds" in next(iter(folded))[1]
        and "over 16 lines" in next(iter(folded))[1]
    )


def test_a_rule_edited_judges_again_only_its_own_cells(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    book = {VUSA: EDGE, ISF: NOISE}
    todo = [Cell(r, line, ladder.START, ladder.END) for r in RULES for line in book]
    at = datetime(2026, 11, 14, tzinfo=UTC)
    assert "4 judged now" in ladder.run(tmp_path, _door(book), {}, todo, lambda: at)
    real = tape.rule_code
    edited = lambda rule: "edited" if rule == RULES[0] else real(rule)  # noqa: E731
    monkeypatch.setattr(tape, "rule_code", edited)
    said = ladder.run(tmp_path, _door(book), {}, todo, lambda: at)
    assert "2 judged now, 2 kept from before" in said
    assert [r["cell"][0] for r in _rows(tmp_path)[4:]] == [RULES[0]] * 2


def test_a_cells_key_names_the_numpy_version_and_keeps_its_trials(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The bootstrap rung draws with numpy, so another numpy judges again; the trials stay
    in the key, as the luck rung corrects for them (B6, DECISIONS 29 Nov)."""
    book, todo = {VUSA: EDGE, ISF: NOISE}, _set(VUSA, ISF)
    at = datetime(2026, 11, 14, tzinfo=UTC)
    assert "2 judged now" in ladder.run(tmp_path, _door(book), {}, todo, lambda: at)
    assert "0 judged now, 2 kept" in ladder.run(tmp_path, _door(book), {}, todo, lambda: at)
    monkeypatch.setattr(np, "__version__", "0.0.0")
    assert "2 judged now, 0 kept" in ladder.run(tmp_path, _door(book), {}, todo, lambda: at)
    assert [row["trials"] for row in _rows(tmp_path)] == [2, 2, 2, 2]


def test_a_run_skips_what_is_kept_and_judges_again_only_what_has_changed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    book, todo = {VUSA: EDGE, ISF: NOISE}, _set(VUSA, ISF)
    start = datetime(2026, 11, 14, tzinfo=UTC)
    tick = iter(start + timedelta(hours=n) for n in range(100))  #: each run an hour on

    def run(home: Path, bars: Bars, pounds: Mapping[date, Decimal], todo: list[Cell]) -> str:
        at = next(tick)
        return ladder.run(home, bars, pounds, todo, lambda: at)

    run(tmp_path, _door(book), {}, todo)
    kept = _file(tmp_path).read_bytes()
    assert "0 judged now, 2 kept from before" in run(tmp_path, _door(book), {}, todo)
    _file(tmp_path).write_bytes(kept + b'{"set": 1, "cel')  #: a stop cut a line short
    run(tmp_path, _door(book), {}, todo)
    assert _file(tmp_path).read_bytes() == kept
    #: one bar of the market mended: both cells stand on it, and each has a new last line
    book[ISF] = (*NOISE[:100], replace(NOISE[100], volume=7), *NOISE[101:])
    assert "2 judged now, 0 kept" in run(tmp_path, _door(book), {}, todo)
    rows = _rows(tmp_path)
    assert [row["cell"][1] for row in rows] == ["VUSA", "ISF", "VUSA", "ISF"]
    assert (
        rows[0]["key"] != rows[2]["key"] and rows[0]["rungs"]["first"] == rows[2]["rungs"]["first"]
    )
    #: the set grown by a dollar line with no bars: three trials now, so all are judged again;
    #: the one that cannot be is kept with its reason and its try time, tried an hour on
    more = _set(VUSA, ISF, AAPL)
    said = run(tmp_path, _door(book), {}, more)
    assert "against 3 trials: 2 judged now, 0 kept from before, 1 could not be judged" in said
    assert "0 judged now, 2 kept from before, 1 could" in run(tmp_path, _door(book), {}, more)
    assert [row["trials"] for row in _rows(tmp_path)] == [2, 2, 2, 2, 3, 3, 3, 3]
    assert _rows(tmp_path)[-1]["error"].startswith("Stale") and "key" not in _rows(tmp_path)[-1]
    #: its bars found, and the pound's rate missing on one planted day: a named gap in that
    #: cell's reason, kept under its key, never a FAULT nor a refused set; the day filled, judged
    book |= {AAPL: EDGE, SPY: NOISE}
    pounds = {bar.day: Decimal("0.8") for bar in EDGE}
    gap = pounds.pop(EDGE[50].day)
    assert "2 kept from before, 1 could not" in run(tmp_path, _door(book), pounds, more)
    row = _rows(tmp_path)[-1]
    assert row["error"].startswith("ValueError: a gap in the pound's rates") and "key" in row
    assert f"no rate of pounds per USD to price {EDGE[50].day}" in row["error"]
    assert "rungs" not in row and len(_rows(tmp_path)) == 9
    pounds[EDGE[50].day] = gap
    said = run(tmp_path, _door(book), pounds, more)
    #: the dollar line joins its rule's pooled folds, so the two pound lines are judged again too
    assert "3 judged now, 0 kept from before, 0 could" in said
    assert _rows(tmp_path)[-1]["answer"] == "THIN" and len(_rows(tmp_path)) == 12
    #: a dearer dollar on one day is another price, in the folds of all three
    pounds[EDGE[50].day] = Decimal("0.9")
    assert "3 judged now, 0 kept" in run(tmp_path, _door(book), pounds, more)
    assert "0 judged now, 3 kept" in run(tmp_path, _door(book), pounds, more)
    monkeypatch.setattr(ladder, "CAPITAL", CAPITAL * 2)  #: a bigger pot is another key
    assert "3 judged now, 0 kept" in run(tmp_path, _door(book), pounds, more)


def test_a_share_dearer_than_a_fifth_of_his_pot_is_refused_by_the_desks_sizing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A refused line is a judged outcome and the set carries on, at his pot as at any."""
    at_capital(monkeypatch, HIS_POT)
    times = 2 * HIS_POT / ROOM.holdings / min(b.low for b in EDGE)  #: a share over a line's room
    dear = [
        replace(
            b, open=b.open * times, high=b.high * times, low=b.low * times, close=b.close * times
        )
        for b in EDGE
    ]
    book = {ISF: NOISE, VUSA: dear, AAPL: EDGE, SPY: NOISE}
    pounds = {bar.day: Decimal("0.8") for bar in EDGE}
    said = ladder.run(tmp_path, _door(book), pounds, _set(VUSA, ISF))
    refused, fine = _rows(tmp_path)
    assert (
        refused["refused"].startswith("refused by the desk's sizing: ") and "error" not in refused
    )
    assert f"the room of {HIS_POT / ROOM.holdings / VUSA.leverage} pounds" in refused["refused"]
    assert "answer" not in refused and fine["answer"] in ("THIN", "FAIL") and "refused" not in fine
    assert "1 judged now, 0 kept from before, 0 could not be judged and are tried" in said
    assert "again next run, 1 refused by the desk's sizing;" in said
    assert "0 judged now, 1 kept" in ladder.run(tmp_path, _door(book), pounds, _set(VUSA, ISF))
    assert verdict.cell_line(refused)[1].startswith("refused by the desk's sizing")


def test_the_ladder_tests_hold_with_spy_and_qqq_out_of_lines(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """SPY and QQQ are reference series, never traded: the ladder finds its market beside them."""
    from desk import lines

    traded = tuple(x for x in LINES if x not in lines.REFERENCE)
    for module in (lines, ladder):  #: every module that bound the list reads it without them
        monkeypatch.setattr(module, "LINES", traded, raising=False)
    assert not {"SPY", "QQQ"} & {x.symbol for x in lines.LINES}
    pounds = {bar.day: Decimal("0.8") for bar in EDGE}
    ladder.run(tmp_path, _door({AAPL: EDGE, SPY: NOISE}), pounds, _set(AAPL))
    (row,) = _rows(tmp_path)
    assert row.get("error") is None and "refused" not in row, row


def test_a_short_line_is_judged_on_its_proxys_longer_bars_and_says_so(tmp_path: Path) -> None:
    vuag = next(line for line in LINES if line.symbol == "VUAG")
    pounds = {bar.day: Decimal("0.8") for bar in EDGE}
    #: VUAG began 1,500 days after SPY; London's market is not held: the proxy is set beside SPY
    book = {vuag: EDGE[1500:], SPY: EDGE}
    ladder.run(tmp_path / "bare", _door(book), pounds, _set(vuag))
    assert _rows(tmp_path / "bare")[0]["from"] == EDGE[0].day.isoformat()
    book[ISF] = NOISE[1000:]  #: London's market, begun late, never clamps SPY standing in
    ladder.run(tmp_path, _door(book), pounds, _set(vuag, VUSA))
    short, plain = _rows(tmp_path)  #: VUSA has no proxy; VUAG's cell stays VUAG, never SPY
    assert short["cell"][1] == "VUAG" and short["proxy"] == "proxy: SPY for VUAG"
    assert short.get("error") is None, short
    assert short["from"] == EDGE[0].day.isoformat() and "proxy" not in plain
    book[vuag] = EDGE  #: no shorter than its proxy: judged on its own bars, no label
    ladder.run(tmp_path / "own", _door(book), pounds, _set(vuag))
    assert "proxy" not in _rows(tmp_path / "own")[0]
    said = verdict.cell_line(short)[1]
    assert said.startswith("proxy: SPY for VUAG <br>")


def test_a_proxied_line_and_its_proxy_are_two_trials_of_the_family_in_either_order(
    tmp_path: Path,
) -> None:
    #: easing 1: VUAG judged on SPY stays a trial of its own, towards more looks, never fewer;
    #: SPY's bars cover the set's start, so SPY's judged name is its entered one
    vuag = next(line for line in LINES if line.symbol == "VUAG")
    pounds = {bar.day: Decimal("0.8") for bar in EDGE}
    book = _door({vuag: EDGE[1500:], SPY: EDGE})
    for order in ((vuag, SPY), (SPY, vuag)):
        home = tmp_path / order[0].symbol
        todo = [Cell("breakout_20_10", line, EDGE[0].day, ladder.END) for line in order]
        ladder.run(home, book, pounds, todo)
        said = [row["rungs"]["luck"][1] for row in _rows(home)]
        assert all("times 2 trials of the breakout_20_10 family" in s for s in said), said


def test_a_line_older_than_its_market_is_judged_from_the_markets_first_bar(tmp_path: Path) -> None:
    pounds = {bar.day: Decimal("0.8") for bar in EDGE}
    book = {VUSA: EDGE, ISF: NOISE[1000:]}  #: London's market begins 1,000 days after VUSA
    ladder.run(tmp_path, _door(book), pounds, _set(VUSA))
    (row,) = _rows(tmp_path)
    assert row.get("error") is None and row["from"] == NOISE[1000].day.isoformat(), row


def test_every_trial_is_counted_before_any_is_run_and_the_count_never_begins_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    register = tmp_path / "ladder" / "set1.trials.jsonl"
    register.parent.mkdir()  #: a first run stopped before its register was whole begins again
    register.with_suffix(".new").write_bytes(trials.HEAD)
    clock, todo = [datetime(2026, 11, 14, 12, 0, tzinfo=UTC)], _set(VUSA, ISF)
    said = ladder.run(tmp_path, _door({}), {}, todo, lambda: clock[0])
    assert "against 2 trials: 0 judged now, 0 kept from before, 2 could not be judged" in said
    assert trials.count(register, ladder.QUESTION) == 2
    #: a line too short to have made a trade waits on its history: with nothing changed it is
    #: never appended again, however long on, and the moment its bars differ it is judged
    short = _door({VUSA: EDGE[:1], ISF: NOISE})
    clock[0] += timedelta(minutes=30)
    ladder.run(tmp_path, short, {}, todo, lambda: clock[0])
    waits = _rows(tmp_path)[2]
    assert "waits on 452" in waits["error"] and "answer" not in waits and "key" in waits
    clock[0] += timedelta(hours=2)
    before = _file(tmp_path).read_bytes()
    ladder.run(tmp_path, short, {}, todo, lambda: clock[0])
    assert (
        _file(tmp_path).read_bytes() == before
        and len(_rows(tmp_path)) == 4
        and _rows(tmp_path)[2] == waits
    )
    ladder.run(tmp_path, _door({VUSA: EDGE, ISF: NOISE}), {}, todo, lambda: clock[0])
    #: both are judged again, for their rule's lines are not as they were: the edge, with
    #: 6 or 7 trades a year pooled over two lines, is too thin to say; the noise fails
    assert [row["answer"] for row in _rows(tmp_path)[-2:]] == ["THIN", "FAIL"]
    holed = NOISE[:4] + NOISE[5:]  #: the market missing Tuesday 5 January 2010, a session
    with pytest.raises(
        folds.Gaps, match="^1 gap in the set's inputs.* ISF has no bar on 2010-01-05"
    ):
        ladder.run(tmp_path / "holed", _door({VUSA: EDGE, ISF: holed}), {}, todo)
    assert not (tmp_path / "holed").exists()  #: refused before its register or a row
    #: a cell with a rung FAULT is a fault; over 1% of the cells and the table is withheld
    ok, bad = {"rungs": {"first": ["WEAK", ""]}}, {"rungs": {"folds": ["FAULT", "no years"]}}
    assert (
        ladder_parts.faults([ok] * 99 + [bad])[1] and not ladder_parts.faults([ok] * 98 + [bad])[1]
    )
    notes = ladder_parts.faults([ok] * 98 + [bad])[0]
    assert notes[-1] == "NOT PUBLISHED: 1 of 99 cells FAULT, 99 judged"
    register.unlink()  #: results with no register beside them: refused, never counted anew
    with pytest.raises(FileNotFoundError, match="no register of trials"):
        ladder.run(tmp_path, _door({}), {}, _set(VUSA, ISF))
    monkeypatch.setitem(cell.RUNGS, "lab.ladder", "edited since")
    with pytest.raises(RuntimeError, match="code on disk has changed"):
        ladder.run(tmp_path, _door({}), {}, _set(VUSA))


@pytest.mark.usefixtures("eased_off")  #: its want is the off ladder's rows, with no placebo rung
def test_a_rule_with_a_figure_on_file_is_judged_only_behind_its_authors_result(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    author, todo = _author(), _set(ISF)  #: the author's market is VUSA; the line judged, ISF
    book = {VUSA: author, ISF: EDGE}
    monkeypatch.setattr(reproduce, "FIGURES", (_figure(Fill.NEXT_OPEN, *AT_CLOSE),))
    said = ladder.run(tmp_path / "missed", _door(book), {}, todo)
    (missed,) = _rows(tmp_path / "missed")
    answer, why = missed["rungs"]["reproduce"]
    assert answer == "DOUBT" and "not reproduced" in why and "first" in missed["rungs"]
    assert "1 judged now" in said and "0 passed" in said
    monkeypatch.setattr(reproduce, "FIGURES", (_figure(Fill.CLOSE, *AT_CLOSE),))
    said = ladder.run(tmp_path / "made", _door(book), {}, todo)
    (made,) = _rows(tmp_path / "made")
    answer, why = made["rungs"]["reproduce"]
    assert answer == "PASS" and "the author's result, a planted author" in why
    #: the folds take the author's result with the rest and are judged: on this one line they
    #: hold 2 or 3 trades a year, too few to say, so the worst fold holds the verdict at THIN
    assert "folds" in made["rungs"] and not {"folds", "reproduce"} & set(made["unrun"])
    answer, why = made["rungs"]["folds"]
    assert answer == made["answer"] == "THIN" and "2022: 3 trades" in why
    assert "every rung run, 0 of them behind" in said
    #: a bar of the author's market mended: another result stands behind it, so judged again
    book[VUSA] = (replace(author[0], volume=7), *author[1:])
    assert "1 judged now, 0 kept" in ladder.run(tmp_path / "made", _door(book), {}, todo)


def test_eased_on_a_cell_is_judged_among_its_rules_lines_not_left_as_could_not(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(verdict, "EASED", True)
    assert "0 could not" in ladder.run(tmp_path, _door({VUSA: EDGE, ISF: NOISE}), {}, _set(VUSA))


def test_a_cells_verdict_counts_its_rules_whole_family_and_is_judged_again_when_it_grows(
    tmp_path: Path,
) -> None:
    #: easing 1 (R-RUNNER-225): the luck correction counts every trial of the rule in every
    #: register of the ladder's folder, an abandoned set's variants among them and no other
    #: rule's; the set's own count stands beside it, and a family that grows is a new key
    old, question = tmp_path / "ladder" / "abandoned.trials.jsonl", "an abandoned set"
    old.parent.mkdir()
    trials.start(old)
    trials.ask(old, question)
    grid = [f"breakout_20_10[entry.n={n}]" for n in (10, 30)]
    trials.enter(old, question, [*grid, "bollinger_pullback on another line"])
    book, todo = _door({VUSA: EDGE, ISF: NOISE}), _set(VUSA, ISF)
    ladder.run(tmp_path, book, {}, todo)
    won = _rows(tmp_path)[0]
    assert won["trials"] == 2, "the set's own count, as before"
    assert "times 4 trials of the breakout_20_10 family" in won["rungs"]["luck"][1]
    assert "0 judged now, 2 kept" in ladder.run(tmp_path, book, {}, todo)
    trials.enter(old, question, ["breakout_20_10[entry.n=50]"])
    assert "2 judged now, 0 kept" in ladder.run(tmp_path, book, {}, todo)
    assert "times 5 trials of the breakout_20_10 family" in _rows(tmp_path)[2]["rungs"]["luck"][1]


def test_the_set_is_every_published_rule_on_every_line_and_its_doors_are_the_desks() -> None:
    made = ladder.cells()
    assert len(made) == len(set(made)) == len(published.PUBLISHED) * len(LINES)
    assert {(c.start, c.end) for c in made} == {(ladder.START, ladder.END)}
    assert ladder.names(made[0])[0] == trials.name(made[0])
    assert ladder.names(made[0]) == [trials.name(made[0])] and ladder.FOLDS == 5
    #: a day's rate is the desk's one rule (desk/carry.py): one over the pound's last close
    #: before it while fresh, none from a close that is no pound's; 2025-04-22, the day after
    #: Easter Monday, whose last close is five days old, has its rate
    step = keeper.DAY
    at = [(date(2025, 4, 17), "1.25"), (date(2025, 4, 23), "3.5"), (date(2025, 4, 24), "1.6")]

    def ask(line: Line, before: date) -> list[Bar]:
        assert (line, before) == (POUND, ladder.END + step)
        return [Bar(when, Decimal(c), Decimal(c), Decimal(c), Decimal(c), 0) for when, c in at]

    pounds = ladder.rates(ask)
    assert pounds[date(2025, 4, 22)] == Decimal("0.8") and date(2025, 4, 21) in pounds
    assert date(2025, 4, 24) not in pounds and pounds[date(2025, 4, 25)] == Decimal("0.625")
    #: the pound above 2 dollars (2007) is inside the desk's one band (1 to 3): it has a rate
    two = Decimal("2.05")
    old = ladder.rates(lambda *_: [Bar(date(2007, 11, 1), two, two, two, two, 0)])
    assert old[date(2007, 11, 2)] == Decimal("0.487805")
    with pytest.raises(SystemExit, match="KESTREL2_DATA names no data folder"):
        ladder_sets.main({})


def test_the_shuffle_is_run_last_and_only_on_a_trial_that_passed_every_rung_before_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    own = Cell("breakout_20_10", VUSA, EDGE[0].day, ladder.END)
    before = {name: (Answer.PASS, "") for name in deflated.NAMED[:-1]}
    ran = verdict.shuffled(own, EDGE, ROOM, {}, before, ())  # the only run of a hundred
    assert ran is not None and ran[0] is Answer.PASS and "100 shuffles" in ran[1]
    monkeypatch.setattr(shuffle, "share", lambda *_: pytest.fail("shuffled for nothing"))
    doubt = before | {"yearly": (Answer.DOUBT, "too good")}
    #: its answer the least, its words its own
    unrun = verdict.shuffled(own, EDGE, ROOM, {}, doubt, ())
    assert unrun is not None and unrun[0] is Answer.DOUBT and "too good" not in unrun[1]
    assert unrun[1].startswith("not run") and "yearly answered DOUBT" in unrun[1]
    assert verdict.shuffled(own, EDGE, ROOM, {}, {"first": before["first"]}, ()) is None


def test_superseded_lines_compact_to_one_per_cell_and_a_stop_mid_rewrite_leaves_the_file_whole(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    file = tmp_path / "set.jsonl"
    old = [{"cell": [k], "n": n} for n, k in enumerate("abaab")]
    file.write_bytes(b"".join(json.dumps(r).encode() + b"\n" for r in old))
    before = ladder_kept.Kept(file)
    last = {k: before.get(k) for k in before.at}
    whole = file.read_bytes()

    def stopped(*_: object) -> Path:
        raise KeyboardInterrupt

    monkeypatch.setattr(Path, "replace", stopped)
    with pytest.raises(KeyboardInterrupt):
        before.compact()
    assert file.read_bytes() == whole  #: a stop mid-rewrite: the old file whole
    monkeypatch.undo()
    before.compact()
    after = ladder_kept.Kept(file)
    assert after.lines == 2 and {k: after.get(k) for k in after.at} == last
    assert file.read_bytes().count(b"\n") == 2


def test_a_cell_that_fails_the_first_rung_runs_no_later_rung(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """His 11 Dec: a first-rung FAIL, whatever its mean, calls no later rung; each is NOT RUN."""
    own = Cell("breakout_20_10", VUSA, EDGE[0].day, ladder.END)
    first = replace(verdict.ready(own, EDGE, {}, ()), answer=Answer.FAIL, t=Decimal("0.5"))
    for later in (
        "_reproduced",
        "_folded",
        "_weathered",
        "stress_answer",
        "shuffled",
        "_plateaued",
    ):
        monkeypatch.setattr(verdict, later, lambda *_a, later=later: pytest.fail(f"{later} ran"))
    monkeypatch.setattr(market, "judge", lambda *_: pytest.fail("market ran"))
    (look,) = deflated.judge([first], 5)
    judged = verdict.judge(
        own, EDGE, ISF, NOISE, {}, 6, (), lambda: pytest.fail("folds"), first, None, look
    )
    assert judged["answer"] == "FAIL" and judged["every"] is False
    assert set(judged["rungs"]) == {"first"}
    assert set(judged["unrun"]) == set(verdict.LATER)
    assert set(judged["unrun"].values()) == {verdict.FIRST_FAILED}


def test_a_cell_is_judged_from_its_handed_pool_reading_no_other_lines_bars(tmp_path: Path) -> None:
    book, todo = {VUSA: EDGE, ISF: NOISE}, _set(VUSA, ISF)
    beside = market.line_for(ladder.MARKETS[VUSA.venue])
    full = _door({**book, beside: EDGE})
    ladder.run(tmp_path, full, {}, todo)
    shared = ladder.Shared(todo, tmp_path / "ladder")
    pool = ladder.handed(todo[0], full, {}, shared)
    allowed = {VUSA, beside, RATE_LINE}

    def narrow(line: Line) -> Sequence[Bar]:
        assert line in allowed, f"{line.symbol}: read beside the handed pool"
        return full(line)

    now = datetime(2026, 1, 1, tzinfo=UTC)
    fresh = ladder.Shared(todo, shared.registers, shared.behind)  #: no pool of its own
    row = ladder._one(todo[0], narrow, {}, (1, 2, False), None, fresh, now, pool)
    assert row == _rows(tmp_path)[0]


@pytest.mark.usefixtures("eased_off")
def test_a_line_of_a_pooled_plan_is_asked_only_what_the_five_checks_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    flags: list[Any] = []
    real, real_declared = verdict.judge, vars(ladder)["_declared"]

    def judged(*a: Any) -> Any:
        flags.append(a[12])
        return real(*a)

    def declared(*a: Any) -> Any:
        flags.append("declared")
        return real_declared(*a)

    monkeypatch.setattr(verdict, "judge", judged)
    monkeypatch.setattr(ladder, "_declared", declared)
    book = {VUSA: EDGE, market.line_for(ladder.MARKETS[VUSA.venue]): EDGE}
    rows = {}
    for pooled in (False, True):
        home = tmp_path / str(pooled)
        ladder.run(home, _door(book), {}, _set(VUSA), plan=replace(ladder.FIRST, pooled=pooled))
        (rows[pooled],) = _rows(home)
    assert flags == [False, "declared", True], "a pooled line asks no declared rung"
    assert rows[True]["key"] != rows[False]["key"], "a pooled row is no whole-line row"
    assert set(verdict.POOL_ASKS) <= set(rows[True]["unrun"]) and "answer" not in rows[True]


def test_two_plans_sharing_a_register_count_each_others_trials_and_one_naming_none_is_unchanged(
    tmp_path: Path,
) -> None:
    one, two = (ladder.Plan(n, f"question {n}", f"set{n}", register="shared") for n in (7, 8))
    cells = _set(VUSA, ISF)
    assert ladder.begun(tmp_path, cells[:1], one)[1] == 1
    assert ladder.begun(tmp_path, cells, two)[1] == 2, "its own two, one of them the first's"
    assert ladder.begun(tmp_path, _set(AAPL), two)[1] == 3
    assert ladder.begun(tmp_path, cells[:1], one)[1] == 3, "the first now counts the second's"
    assert ladder.begun(tmp_path, cells, one)[1] == 3, "entered through either, counted once"
    shared = tmp_path / "ladder" / "shared.trials.jsonl"
    assert trials.held(shared) == 3 and not (tmp_path / "ladder" / "set7.trials.jsonl").exists()
    alone = ladder.Plan(9, "question 9", "set9")
    assert alone.trials_stem == "set9" and ladder.begun(tmp_path, cells, alone)[1] == 2
    assert trials.held(tmp_path / "ladder" / "set9.trials.jsonl") == 2
