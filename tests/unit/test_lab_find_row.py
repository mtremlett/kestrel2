"""A find of the search ends as an answer of the ladder, under every try it was picked from
(RB-828)."""

from __future__ import annotations

import json
import runpy
import sys
from collections.abc import Sequence
from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import numpy as np
import pytest

from desk import venues
from desk.lines import TAG, Line
from desk.store import Bar
from lab import (
    cell,
    find_row,
    grid_queue,
    grid_search,
    judge_board,
    judge_catalogue_tries,
    judge_results,
    judge_rung_command,
    judge_strategies,
    judge_ticket,
    judge_top,
    judge_traded,
    judge_trial,
    judge_tries,
    universe,
)
from lab.grid_finds import Found, Kind
from lab.grid_queue import Entry
from lab.judge_book import FULL
from lab.judge_holdings import Holdings
from lab.presets import Overlay

RAN = date(2026, 12, 28)
FAMILY = "price_vs_ema_vs_time"
DAYS = venues.sessions("US", date(2003, 1, 2), date(2020, 12, 31))
GLD = next(ln for ln in universe.UNIVERSE if (ln.venue, ln.symbol) == ("US", "GLD"))
FIND = Entry(FAMILY, (30,), "US-GLD", "daily", "support_trail", 900_000)


def _bars(fund: str) -> list[Bar]:
    """A made-up fund: long rises and shorter falls, so a 30-day average earns; cash level."""
    at = np.arange(len(DAYS))
    swing = 0.0 if fund == "SHY" else 0.004 + 0.001 * (fund == "GLD")
    moves = swing * np.sign(np.sin(2 * np.pi * at / 44) + 0.2) + 0.0001 * (at % 7)
    closes = [Decimal(str(round(float(p), 2))) for p in 100 * np.exp(np.cumsum(moves))]
    opens = [closes[0], *closes[:-1]]
    rows = zip(DAYS, opens, closes, strict=True)
    return [Bar(d, o, max(o, c), min(o, c), c, 1_000_000) for d, o, c in rows]


HELD = {
    name + tail: bars
    for name, bars in ((fund, _bars(fund)) for fund in ("SPY", "GLD", "SHY"))
    for tail in ("", TAG)
}


def door(line: Line) -> Sequence[Bar]:
    """The made-up store."""
    if line.symbol not in HELD:
        raise ValueError(f"{line.symbol} is not held")
    return HELD[line.symbol]


def _names(home: Path, capsys: pytest.CaptureFixture[str], patch: pytest.MonkeyPatch) -> list[str]:
    """The names the board's own command prints, its count held to."""
    patch.setenv("KESTREL2_DATA", str(home))
    patch.setattr(sys, "argv", ["judge_board", "--names"])
    patch.delitem(sys.modules, "lab.judge_board", raising=False)
    capsys.readouterr()
    with pytest.raises(SystemExit):
        runpy.run_module("lab.judge_board", run_name="__main__")
    head, *names = capsys.readouterr().out.splitlines()
    assert head == f"NAMES {len(names)}"
    return names


def test_a_planted_find_ends_as_a_ladder_answer_and_is_never_asked_twice(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """From the search's own kept file to the final judge's kept answer with no hand: the board
    prints its name, takes it, asks every rung and keeps the answer; then prints it no more."""
    folder = tmp_path / "grind"
    folder.mkdir()
    settings = [(n,) for n in (24, 27, 30, 33, 37)]
    grid_search.search(FAMILY, HELD["GLD"], settings, folder / f"{FAMILY}-US-GLD.jsonl")
    refused, _ = grid_queue.judge_kept(folder, door, tmp_path / grid_queue.WAITING_FILE)
    asked = [n for n in _names(tmp_path, capsys, monkeypatch) if n.startswith("find-")]
    assert not refused and asked and all(name.endswith("-15") for name in asked)
    monkeypatch.setattr(judge_board, "_up", lambda: judge_board.BOARD_RUNGS)  #: proven elsewhere
    row, _ = judge_board.command(door, RAN, only=asked[0], keep=tmp_path)
    assert judge_board.FINAL in row and "one of 15 tries, on GLD" in row
    kept = tmp_path / "judge" / "verdicts.jsonl"
    (answer,) = [json.loads(line) for line in kept.read_text("utf-8").splitlines()]
    assert answer["strategy"] == asked[0]
    assert set(answer["rungs"]) == {rung.name for rung in judge_board.BOARD_RUNGS}
    assert asked[0] in _names(tmp_path, capsys, monkeypatch)  #: an unproven ladder's is no answer
    kept.write_text(json.dumps(answer | {"verdict": "refused"}) + "\n", encoding="utf-8")
    (tmp_path / judge_results.RESULTS).unlink()  #: the same answer beside, unproven too
    left = [n for n in _names(tmp_path, capsys, monkeypatch) if n.startswith("find-")]
    assert left == asked[1:]


def test_a_finds_row_trades_as_the_search_did_and_counts_every_try_it_was_picked_from() -> None:
    """Its book buys and sells at the opens the search did; luck's mark, the real-money mark and the
    final judge's count are those of 900,000 tries and all the desk's rules, never of one."""
    told: dict[str, object] = {}

    def take(*_given: object, **more: object) -> tuple[str, ...]:
        told.update(more)
        return ("a row",)

    assert judge_board.command(door, RAN, only=FIND.name, take=take) == ("a row",)
    rule = judge_strategies.REGISTERED[FIND.name]
    assert rule.how is not None and rule.how.fills is not None and rule.again is not None
    bars = HELD["GLD"]
    decided = _decided(bars)
    inside = [any(b <= n and (s is None or n < s) for b, s in decided) for n in range(len(bars))]
    assert (rule.decided[:, 1] == np.array(inside) * FULL).all() and 0 < sum(inside) < len(bars)
    assert not rule.decided[:, [0, 2]].any()
    assert rule.how.fills[:, 1].tolist() == [round(bar.open * 100) for bar in bars]
    for sessions in (400, 700):  #: decided again on its first sessions alone, it says the same
        assert (rule.again.cut(sessions) == rule.decided[:sessions]).all()
    searched = 900_000 + judge_catalogue_tries.ledger()
    assert told["searched"] == searched
    assert judge_catalogue_tries.real_money((), searched) == judge_tries.shared(searched) > 5
    assert judge_catalogue_tries.real_money((), 7) == judge_catalogue_tries.real_money()


def _decided(bars: Sequence[Bar]) -> list[tuple[int, int | None]]:
    """What the search's engine decides for the find: the bars of its buys and its sales."""

    decided = cell.family(FAMILY, bars, [(30,)])[0][Overlay(FIND.stop)]
    assert not isinstance(decided, str)
    return decided


def test_a_find_the_board_has_no_row_for_is_named_with_why_and_never_among_the_names(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """London's, the hour's and a pooled find; one whose prices are not held waits in words; a name
    the search could not have made is refused; and no ticket, ranking or pound figure takes one."""
    rows = {
        ("LSE-VUSA", "daily"): "not New York's",
        ("US-GLD", "1h"): "rungs read daily closes",
        ("a list", "daily"): "pooled over a list",
    }
    file = tmp_path / grid_queue.WAITING_FILE
    lines = [[FAMILY, [30], line, frame, "fixed", 9] for line, frame in rows]
    file.write_text("".join(json.dumps(row) + "\n" for row in lines), encoding="utf-8")
    for entry, why in zip(grid_queue.waiting(file), rows.values(), strict=True):
        assert why in find_row.unasked(entry)
    (skipped,) = judge_board.command(door, RAN, only=grid_queue.waiting(file)[0].name)
    assert "skipped" in skipped and "not New York's" in skipped
    assert not [n for n in _names(tmp_path, capsys, monkeypatch) if n.startswith("find-")]
    absent = Entry(FAMILY, (30,), "US-BRK-B", "daily", "fixed", 9)
    assert find_row.named(absent.name) == absent
    (waits,) = judge_board.command(door, RAN, only=absent.name)
    assert "WAITS DATA" in waits and "BRK-B" in waits
    wrong = (("-30-", "-300-"), ("900000", "0"), ("-30-", "-x-"), ("-US-GLD-daily", ""))
    for odd in (FIND.name.replace(*swap) for swap in wrong):
        with pytest.raises(judge_board.Refused, match="no find the search could have made"):
            judge_board.command(door, RAN, only=odd)
    assert judge_ticket.barred(FIND.name) == find_row.NO_TICKET
    assert isinstance(judge_traded.read(FIND.name, door, {}), judge_traded.NotJudged)
    assert judge_board._lacking(FIND.name, door) == find_row.SEALED
    monkeypatch.setattr(judge_trial, "sound", lambda _: {FIND.name: {}})
    monkeypatch.setattr(judge_results, "newest", lambda _: {})
    monkeypatch.setattr(judge_top, "why_out", lambda _: "")
    monkeypatch.setattr(judge_top, "ranked", lambda names, *_: (RAN, "up", dict.fromkeys(names)))
    ranked = judge_top.rank(tmp_path, door, datetime(2026, 12, 28))
    assert "its own funds" in ranked["out"][FIND.name] and not ranked["figures"]


def test_a_find_answered_under_fewer_tries_is_asked_again_under_the_larger_count(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Picked again from more tries, the answer under the smaller count no longer stands for it."""
    file, env = tmp_path / grid_queue.WAITING_FILE, {"KESTREL2_DATA": str(tmp_path)}
    found = Found(Kind.FIND, FIND.setting, "a find")
    where = {"family": FAMILY, "line": FIND.line, "timeframe": "daily", "stop": FIND.stop}
    grid_queue.add(file, found, tries=FIND.tries, **where)
    monkeypatch.setattr(judge_results, "newest", lambda _: {FIND.name: {"verdict": "refused"}})
    assert find_row.names(env) == ()
    grid_queue.add(file, found, tries=950_000, **where)
    assert find_row.names(env) == (replace(FIND, tries=950_000).name,)


@pytest.mark.parametrize("fault", ["a day twice", "a day more", "a day less"])
def test_a_line_whose_bars_are_not_the_boards_days_waits_and_is_never_priced_a_day_off(
    fault: str,
) -> None:
    """Its decisions are laid on the board's days from the end, so one bar too many or too few
    would price each on another day's close: such a line is asked of no rung."""
    bars = list(HELD["GLD"])
    after = venues.sessions("US", DAYS[-1], date(2021, 1, 31))[1]
    odd = {
        "a day twice": [*bars[:3000], bars[2999], *bars[3000:]],
        "a day more": [*bars, replace(bars[-1], day=after)],
        "a day less": bars[:2999] + bars[3000:],
    }[fault]

    def held(line: Line) -> Sequence[Bar]:
        return odd if line.symbol == "GLD" else door(line)

    def take(*_given: object, **_more: object) -> tuple[str, ...]:
        raise AssertionError("a rung was asked")

    (said,) = judge_board.command(held, RAN, only=FIND.name, take=take)
    assert "WAITS DATA" in said


STALE = [
    FIND.name.replace("-30-", "-300-"),
    FIND.name.replace(FAMILY, "gone"),
    FIND.name.replace("-30-", "--1.5-"),
    "find-torn",
]


@pytest.mark.parametrize("stale", STALE)
def test_a_kept_answer_of_a_find_the_search_no_longer_makes_stops_no_other(
    stale: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Its family's range changed since, or its name is not whole: the ranking, the tickets and the
    pound figures pass it by as any find, and every other strategy is still ranked."""
    monkeypatch.setattr(judge_trial, "sound", lambda _: {stale: {}, "a rule": {}})
    monkeypatch.setattr(judge_results, "newest", lambda _: {stale: {}, "a rule": {}})
    monkeypatch.setattr(judge_top, "why_out", lambda _: "")
    asked: list[str] = []

    def ranked(names: list[str], *_: object) -> tuple[date, str, dict[str, object]]:
        asked.extend(names)
        return RAN, "up", {}

    monkeypatch.setattr(judge_top, "ranked", ranked)
    out = judge_top.rank(tmp_path, door, datetime(2026, 12, 28))["out"]
    assert asked == ["a rule"] and "its own funds" in out[stale]
    assert judge_ticket.barred(stale) == find_row.NO_TICKET
    assert isinstance(judge_traded.read(stale, door, {}), judge_traded.NotJudged)
    assert judge_board._lacking(stale, door) == find_row.SEALED


def test_every_find_listed_is_one_the_board_accepts_and_an_odd_line_stops_no_other(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A setting off the range, below nothing or not whole, and a family gone, are on the list and
    never among the names; a line that is no find is said and passed over; the good one is named."""
    where = ["US-GLD", "daily", FIND.stop, 9]
    gone = [[FAMILY, s, *where] for s in ([300], [-1], ["30.5"], [30, 30])]
    odd = [7, {"a": 1}, [FAMILY, [30]], [FAMILY, ["x"], *where], [[], [30], *where]]
    lines = [*gone, ["gone", [30], *where], *odd, [FAMILY, [30], *where]]
    file = tmp_path / grid_queue.WAITING_FILE
    file.write_text("".join(json.dumps(line) + "\n" for line in lines), encoding="utf-8")
    entries = grid_queue.waiting(file)
    assert len(entries) == 6 and capsys.readouterr().err.count("no find") == len(odd)
    assert all("none the search walks" in find_row.unasked(entry) for entry in entries[:-1])
    names = find_row.names({"KESTREL2_DATA": str(tmp_path)})
    assert names == (entries[-1].name,) and find_row.named(names[0]) == entries[-1]


def test_a_find_never_joins_the_candidates_nor_moves_the_mark_the_others_are_picked_at() -> None:
    """Its figure of 4.5 was the best of 900,000 tries, not of the 1,400 the list counts."""
    rungs = {"luck": [True, 3.5, 3.16], "market": [False, 3.9, 3.97]}
    row = {"rungs": rungs, "told": {"beyond": 0.02}, "verdict": "refused"}
    others = {"a rule": row, "another": row}
    best = row | {"rungs": rungs | {"market": [False, 4.5, 3.97]}}
    alone = judge_results.picked(others)
    assert (
        alone.startswith("CANDIDATES") and judge_results.picked(others | {FIND.name: best}) == alone
    )


def test_a_shares_move_on_record_is_its_own_and_one_nobody_recorded_still_waits(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A share of pennies fell from 12.19p to 7.86p, as NVDA did in 2004: 12 to 8 in whole pence, a
    split's size by the rounding alone. On record it is no fault of its find; off it, or recorded
    at another close, it is refused by name; and nothing is left told once the find is answered."""
    prices = [
        Decimal("0.1213" if n < 2000 else "0.0786") + Decimal((n - 2000) % 7) / 10_000
        for n in range(len(DAYS))
    ]
    share = [Bar(d, p, p, p, p, 1) for d, p in zip(DAYS, prices, strict=True)]

    def held(line: Line) -> Sequence[Bar]:
        return share if line.symbol == "GLD" else door(line)

    def refused(*given: object, **_more: object) -> tuple[str, ...]:
        h = Holdings(FIND.name, np.asarray(given[1]), DAYS)
        return tuple(left.why for left in judge_rung_command.refused(h))

    def asked(record: dict[date, Decimal]) -> tuple[str, ...]:
        kept = {"GLD": record}
        monkeypatch.setattr(judge_rung_command, "confirmed", lambda fund: kept.get(fund, {}))
        return judge_board.command(held, RAN, only=FIND.name, take=refused)

    assert asked({DAYS[2000]: Decimal("0.0786")}) == ()
    assert not [name for name in judge_rung_command.TRUE if name.startswith("line-")]
    for record in ({}, {DAYS[2000]: Decimal("0.0900")}):
        (why,) = asked(record)
        assert "12.0 to 8.0" in why and "nobody recorded" in why
