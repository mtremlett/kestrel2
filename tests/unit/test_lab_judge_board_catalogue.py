"""RB-351: the board judges each rule of the research catalogue by its name."""

from __future__ import annotations

import runpy
import sys
from collections.abc import Callable, Iterator, Sequence
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import numpy as np
import pytest
from numpy.typing import NDArray

from desk.grimes import GRIMES
from desk.lines import TAG, Line
from desk.store import Bar
from lab import judge_board as jb
from lab import (
    judge_book,
    judge_catalogue,
    judge_counted,
    judge_luck,
    judge_strategies,
    judge_tries,
    ladder_epon,
    ladder_sets,
    rulebook,
    variants,
)
from lab.judge_holdings import Holdings
from lab.judge_kept import Store
from lab.spec import Holding

RAN = date(2026, 12, 14)
RULE = "donchian_channel_breakout"  #: a real rule of the book the funds can feed
DAYS = 2600  #: ten years of sessions, so the walk rung asks the rule year by year
EDGE = 1  #: the one fund that truly rises; the rest wander
Grid = NDArray[np.int64]


@pytest.fixture(autouse=True)
def _given(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """The board's rungs handed over proved, and no catalogue rule left registered."""
    monkeypatch.setattr(jb, "_up", lambda: jb.BOARD_RUNGS)
    monkeypatch.setattr(judge_counted, "standing", lambda _: judge_counted.Standing("c" * 64))
    yield
    judge_strategies.REGISTERED.clear()


@pytest.fixture(scope="module")
def closes() -> Grid:
    """Ten kinds' closes, whole pence, each a driftless random walk but the one that rises."""
    steps = np.random.default_rng(2).normal(0, 0.01, (DAYS, judge_strategies.KINDS))
    steps[:, EDGE] += 0.00125  #: a true edge, its yearly Sharpe under the 2 stopped as too good
    return np.asarray(np.round(10_000 * np.exp(np.cumsum(steps, axis=0))), dtype=np.int64)


Door = Callable[[Line], Sequence[Bar]]


@pytest.fixture(scope="module")
def door(closes: Grid) -> Door:
    """The funds' dividend-in twins as the price door hands them to the board's command."""
    days = [date(2020, 1, 1) + timedelta(n) for n in range(DAYS)]
    held = {
        line.symbol + TAG: [
            Bar(d, *(Decimal(int(c)) / 100,) * 4, 0)
            for d, c in zip(days, closes[:, i], strict=True)
        ]
        for i, line in enumerate(jb.funds())
    }
    return lambda line: held[line.symbol]


def _luck_alone(monkeypatch: pytest.MonkeyPatch) -> None:
    """The board asks its luck rung alone: the others' answers are other tests'."""
    luck = tuple(r for r in jb.BOARD_RUNGS if r.name == "luck")
    monkeypatch.setattr(jb, "_up", lambda: luck)


def _edge() -> Grid:
    """In the fund that truly rises, out one day in a hundred so it trades."""
    decided = np.zeros((DAYS, judge_strategies.KINDS), dtype=np.int64)
    decided[:, EDGE] = np.where(np.arange(DAYS) % 100 == 99, 0, judge_book.FULL)
    return decided


def _coin(seed: int) -> Grid:
    """In the first, driftless fund on the days a coin says so: no edge."""
    decided = np.zeros((DAYS, judge_strategies.KINDS), dtype=np.int64)
    decided[:, 0] = np.random.default_rng(1000 + seed).integers(0, 2, DAYS) * judge_book.FULL
    return decided


def test_a_registered_catalogue_rule_is_held_a_day_late_on_the_closes_it_decided_on_and_no_others(
    closes: Grid,
) -> None:
    """The board's one `held` serves a catalogue rule's decisions a day late, on its own closes or
    their first days alone; other closes of the same shape, and a grid of another shape, are
    refused; the rule asked before it is forgotten."""
    decided = _coin(0)
    judge_strategies.register("rule_x", closes, decided)
    got = judge_strategies.held("rule_x", closes)
    assert np.array_equal(got[1:], decided[:-1]) and not got[0].any()
    assert np.array_equal(judge_strategies.held("rule_x", closes[:300]), got[:300])
    moved = closes.copy()
    moved[7, 3] += 1
    with pytest.raises(ValueError, match="rule_x: decided on other closes"):
        judge_strategies.held("rule_x", moved)
    with pytest.raises(ValueError, match="rule_y: its decisions are"):
        judge_strategies.register("rule_y", closes, decided[:-1])
    judge_strategies.register("rule_z", closes, decided)
    assert set(judge_strategies.REGISTERED) == {"rule_z"}


def test_the_board_judges_a_catalogue_rule_by_its_name_at_the_mark_of_every_rule_tried(
    door: Door, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Through the command on over five years of prices, a rule of the book is answered by every
    rung, the walk's year by year among them, at a luck mark over 3.8, a four's own still 3.16;
    the same closes with highs it never clears are asked anew and never bought; one the funds'
    daily bars cannot feed is named and skipped with its reason; a fault inside it is no skip."""
    row = jb.command(door, RAN, only=RULE)[0]
    assert row.startswith(RULE) and row.endswith(f"judged {RAN}") and "luck figure " in row
    assert all(f"{r.name} yes" in row or f"{r.name} no" in row for r in jb.BOARD_RUNGS), row
    assert row.partition(jb.FINAL)[2].startswith("refused by ")
    assert float(row.partition("; luck figure ")[2].split("(mark ")[1].split(")")[0]) > 3.8
    four = jb.command(door, RAN, only="ten-month average")[0]
    assert "(mark 3.16)" in four.partition("; luck figure ")[2], four

    def high(line: Line) -> list[Bar]:
        return [replace(b, high=b.high * 1000) for b in door(line)]

    kept = Store(tmp_path)
    assert jb.command(door, RAN, only=RULE, store=kept)[0] == row
    assert "nothing to judge (0 trades" in jb.command(high, RAN, only=RULE, store=kept)[0]
    skipped = jb.command(door, RAN, only="zweig_breadth_thrust")
    assert skipped[0].startswith("zweig_breadth_thrust: skipped, ") and len(skipped) == 1

    def broken(*_: object) -> Grid:
        raise ValueError("a fault in the rule")

    monkeypatch.setattr(judge_catalogue, "decided", broken)
    with pytest.raises(jb.Refused, match="a fault in the rule"):
        jb.command(door, RAN, only=RULE)


def test_a_rule_whose_catalogue_row_says_next_open_earns_from_the_next_sessions_open(
    closes: Grid, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RB-480: decided once at close T, a planted rule is bought at T+1's open, so its first gain is
    that day's open to its close; a day with no open held trades at its close, and the row says so;
    one of the board's other four, which has no catalogue row, still trades at the close."""
    assert rulebook.specs()[RULE].holding is Holding.NEXT_OPEN
    days = tuple(date(2020, 1, 1) + timedelta(n) for n in range(DAYS))
    at, blank = 500, 700  #: the decision's day, and a day no open is held
    opens = np.asarray(np.round(closes * 0.95), dtype=np.int64)
    opens[blank] = 0
    funds = [
        [
            Bar(d, Decimal(int(o)) / 100, c := Decimal(int(k)) / 100, min(c, c * 9 / 10), c, 0)
            for d, o, k in zip(days, opens[:, i], closes[:, i], strict=True)
        ]
        for i in range(judge_strategies.KINDS)
    ]
    plant = np.zeros_like(closes)
    plant[at:, EDGE] = judge_book.FULL * 9 // 10
    monkeypatch.setattr(judge_catalogue, "decided", lambda *_: plant)
    skipped, said = jb._catalogue(RULE, funds, closes, days)
    assert skipped is None and said == "; traded at the next open, at the close on 1 day with none"
    free = judge_book.Costs(0, 0, 0)
    book = Holdings(RULE, closes, days).book(10**9, free)
    assert not book.returns[: at + 1].any(), "nothing is earned up to the close it decides at"
    assert book.returns[at + 1] == pytest.approx(0.9 * (1 / 0.95 - 1), abs=1e-4)
    fills = judge_strategies.REGISTERED[RULE].how
    assert fills is not None and fills.fills is not None
    assert np.array_equal(fills.fills[blank], closes[blank])
    assert np.array_equal(np.delete(fills.fills, blank, 0), np.delete(opens, blank, 0))
    assert jb._catalogue("turn of the month", funds, closes, days) == (None, "")
    assert judge_strategies.REGISTERED["turn of the month"].how is None


def test_a_fund_that_starts_late_and_has_a_hole_fills_each_open_on_its_own_day() -> None:
    """#6795's blind review: the grid's rows are every fund's sessions together, so an open is laid
    on its own day's row, never at its place in its fund's list, where a buy would be filled at a
    later day's price; each day a fund has no bar trades at the close, and is counted once."""
    days = tuple(date(2020, 1, 1) + timedelta(n) for n in range(12))
    late, hole = 3, 7  #: the second fund starts on the first and lacks the other
    closes = np.full((len(days), 2), 10_000, dtype=np.int64)
    opens = np.column_stack([9_000 + np.arange(len(days)), 8_000 + np.arange(len(days))])

    def bar(row: int, fund: int) -> Bar:
        low, close = Decimal(1), Decimal(100)
        return Bar(days[row], Decimal(int(opens[row, fund])) / 100, close, low, close, 0)

    held = [n for n in range(len(days)) if n >= late and n != hole]
    funds = [[bar(n, 0) for n in range(len(days))], [bar(n, 1) for n in held]]
    how, said = judge_catalogue.trades(RULE, funds, closes, days)
    assert how is not None and how.fills is not None
    assert np.array_equal(how.fills[:, 0], opens[:, 0])
    assert np.array_equal(how.fills[held, 1], opens[held, 1])
    assert (how.fills[[0, 1, 2, hole], 1] == 10_000).all()
    assert said == "; traded at the next open, at the close on 4 days with none"


def test_a_grimes_setup_and_one_of_the_other_four_get_a_row_from_every_rung_and_a_minutes_rule_its_reason(  # noqa: E501
    door: Door,
) -> None:
    """RB-403: through the command, each at the count's own mark; a rule on bars of minutes is
    skipped with its reason, and a name no rule has is still refused."""
    mark = judge_tries.mark(judge_tries.count(jb._tried_with(RULE, ())))
    for name in ("ag08_macd_hook", "risk-balanced holding"):
        row = jb.command(door, RAN, only=name)[0]
        assert row.startswith(f"{name}: ") and jb.FINAL in row, row
        assert all(f"{r.name} yes" in row or f"{r.name} no" in row for r in jb.BOARD_RUNGS), row
        assert f"luck yes (mark {mark})" in row or f"luck no (mark {mark})" in row, row
        assert ("; machinery test, not evidence" in row) == (name in GRIMES), row
    (said,) = jb.command(door, RAN, only="zoo_gap_fade_5m")
    assert said.startswith("zoo_gap_fade_5m: skipped, ") and "bars of minutes" in said
    with pytest.raises(jb.Refused, match="no_such_rule: no such strategy"):
        jb.command(door, RAN, only="no_such_rule")


def test_the_luck_mark_a_catalogue_rule_must_beat_counts_every_rule_tried_and_193_no_edge_rules_pass_none() -> (  # noqa: E501 - the card names this check
    None
):
    """The tries the board itself counts for a catalogue rule hold every rule of the book, every
    filed setting, every daily rule and the eight, beside any it is handed; the four's are as
    handed beside the four's month-end forms."""
    tries = set(jb._tried_with(RULE, ()))
    counted = {t.rule for t in tries}
    book = rulebook.specs()
    assert counted >= {*book, *rulebook.daily(), *judge_strategies.EIGHT}
    assert counted >= {v.spec.name for v in variants.family(book)}
    assert judge_tries.count(jb._tried_with(RULE, ())) == len(tries) >= len(counted) >= 193
    mine = (judge_tries.Try("mine", ()),)
    assert judge_tries.count(jb._tried_with(RULE, mine)) == len(tries) + 1
    month_ends = tuple(judge_tries.Try(f"{n} at month ends", ()) for n in judge_strategies.THE_FOUR)
    assert tuple(jb._tried_with("trend blend", mine)) == (*mine, *month_ends)


def test_the_boards_own_mark_passes_a_planted_true_edge_and_none_of_193_no_edge_rules(
    door: Door, closes: Grid, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The mark the command judges a catalogue rule at is the count's own, above the four's 3.16:
    at it a planted rule with a true edge passes luck, a coin's is refused, and of 193 coins, each
    giving a figure, none reaches it."""
    _luck_alone(monkeypatch)
    mark = judge_tries.mark(judge_tries.count(jb._tried_with(RULE, ())))
    assert mark > judge_tries.mark(193) > judge_tries.FLOOR_MARK
    said = {}
    for kind, plant in (("edge", _edge()), ("coin", _coin(0))):
        monkeypatch.setattr(judge_catalogue, "decided", lambda *_, plant=plant: plant)
        said[kind] = jb.command(door, RAN, only=RULE)[0]
        assert f"(mark {mark})" in said[kind].partition("; luck figure ")[2], said[kind]
    assert f"luck yes (mark {mark})" in said["edge"], said["edge"]
    assert f"luck no (mark {mark})" in said["coin"], said["coin"]
    figures = []
    for seed in range(193):
        judge_strategies.register("coin", closes, _coin(seed))
        book, trades = Holdings("coin", closes, ()).own_book()
        got = judge_luck.read(book, 0.0, trades, mark)
        assert isinstance(got, judge_luck.Read), (seed, got)
        figures.append(got.figure)
    assert len(set(figures)) == 193 and max(figures) < mark


def test_the_names_the_board_prints_are_each_accepted_once_the_four_first_then_epons_own(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """`--names` judges nothing: a count, then one name a line, the four, then the rules of EPON's
    plan, then the rest by name; each is taken by the board and fed by the funds, none twice, and
    every rule left out is one the catalogue refuses."""
    monkeypatch.setattr(sys, "argv", ["judge_board", "--names"])
    monkeypatch.delitem(sys.modules, "lab.judge_board")
    with pytest.raises(SystemExit) as ended:
        runpy.run_module("lab.judge_board", run_name="__main__")
    head, *names = capsys.readouterr().out.splitlines()
    assert ended.value.code == 0 and head == f"NAMES {len(names)}"
    assert len(set(names)) == len(names) and names[:4] == list(judge_strategies.THE_FOUR)
    four = len(judge_strategies.THE_FOUR)
    assert all(n.endswith(" at month ends") for n in names[four : 2 * four])
    epon = [n for n in ladder_epon.eponymous() if n in names]
    assert len(epon) >= 20 and names[2 * four : 2 * four + len(epon)] == epon
    rest = names[2 * four + len(epon) :]
    assert rest == sorted(rest)
    monkeypatch.setattr(jb, "_tried_with", lambda _, tries: tries)
    for name in names:
        with pytest.raises(jb.Refused, match="not held"):  #: taken by name, stopped at the prices
            jb.command(lambda _: [], RAN, only=name)
    flat = [[Bar(RAN + timedelta(n), *(Decimal(100),) * 4, 0) for n in range(5)]] * 10
    for name in names[2 * four :]:
        assert judge_catalogue.decided(name, flat).shape == (5, 10)
    left = set(rulebook.daily()) - set(names)
    assert left and all(judge_catalogue.refusal(name) for name in left)


def test_every_catalogue_rule_is_judged_by_its_name_or_refused_by_name_with_the_reason() -> None:
    """The one guard that no rule of the catalogue is judged nowhere: the old ladder's sets of ten
    are gone, and a new rule the board cannot run must be named here with why."""
    everything = {*rulebook.rules(), *rulebook.specs()}
    why = {name: judge_catalogue.lacks(name) for name in everything}
    refused = {name: said[0] for name, said in why.items() if said}
    assert refused == {
        "mansfield_rs_momentum": judge_catalogue.Lacks.MARKET,
        "zweig_breadth_thrust": judge_catalogue.Lacks.MARKET,
        "vwap_mean_revert": judge_catalogue.Lacks.MINUTES,
        "night_gold": judge_catalogue.Lacks.OPENS,
        "overnight_baseline": judge_catalogue.Lacks.OPENS,
        "same_day_baseline": judge_catalogue.Lacks.OPENS,
    }
    judged = set(jb.rules())
    assert everything - judged == set(refused)
    assert {"video_donchian_20", "video_ema_cross_9_21"} <= judged
    assert not [word for word in ladder_sets.SETS if word.startswith("ten")]
