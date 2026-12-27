"""RB-403: every rule the desk has written is judged by the board or refused with its reason."""

from __future__ import annotations

import ast
import importlib
from collections import Counter
from datetime import date
from decimal import Decimal
from fnmatch import fnmatch
from pathlib import Path

import numpy as np
import pytest
from numpy.typing import NDArray

from desk import venues
from desk.grimes import GRIMES
from desk.store import Bar
from lab import judge_board as jb
from lab import (
    judge_catalogue,
    judge_catalogue_tries,
    judge_listing,
    judge_strategies,
    rulebook,
    search_door,
    variants,
)
from lab.judge_book import FULL
from lab.judge_catalogue import Lacks

ROOT = Path(__file__).parents[2]
#: a rule's shape, a frame others fill or the engine's own part, never a rule asked by name
FRAMES = {"Rule", "IntradayRule", "_Channel", "_Day", "Grimes"}
#: a Python port whose catalogue row of the same rule is the one listed
PORTS = {"ZweigBreadthThrust": "zweig_breadth_thrust"}


Grid = NDArray[np.int64]


def _days(count: int) -> tuple[date, ...]:
    """The first US sessions from the start of 2020."""
    return venues.sessions("US", date(2020, 1, 1), date(2023, 12, 31))[:count]


def _funds(closes: Grid) -> list[list[Bar]]:
    """Ten funds' daily bars, whole-pound closes, a column a fund, each bar one price."""
    days = _days(len(closes))
    return [
        [Bar(d, *(Decimal(int(c)),) * 4, 1) for d, c in zip(days, column, strict=True)]
        for column in closes.T
    ]


def _wander(days: int) -> Grid:
    """Ten funds wandering with no drift."""
    steps = np.random.default_rng(403).normal(0, 0.01, (days, judge_strategies.KINDS))
    return np.asarray(np.round(10_000 * np.exp(np.cumsum(steps, axis=0))), dtype=np.int64)


def _rule_classes() -> dict[str, type]:
    """Each class with a two-input `step` in the files where rules are written."""
    found = {}
    for path in sorted([*ROOT.glob("desk/*.py"), *ROOT.glob("lab/*.py")]):
        at = path.relative_to(ROOT).as_posix()
        if at == "lab/spec.py" or not any(fnmatch(at, home) for home in rulebook.HOMES):
            continue  #: spec.py's one class is every catalogue row's
        module = importlib.import_module(at.removesuffix(".py").replace("/", "."))
        for node in ast.parse(path.read_text(encoding="utf-8")).body:
            if isinstance(node, ast.ClassDef) and any(
                isinstance(part, ast.FunctionDef)
                and part.name in ("step", "arm", "signal")
                and len(part.args.args) in (2, 3)
                for part in node.body
            ):
                found[node.name] = getattr(module, node.name)
    return found


def test_every_rule_written_in_the_code_is_judged_or_refused_with_its_reason() -> None:
    """The classes are found in the code, not in the listing, so a rule wired nowhere is seen."""
    listed = {one.name: one for one in judge_listing.listing()}
    made = [make for make in judge_listing.written().values() if isinstance(make, type)]
    parents = {parent for make in made for parent in make.__mro__}
    classes = _rule_classes()
    assert len(classes) > 30
    skipped = FRAMES | {"Trade"} | set(PORTS)  #: Trade is a position's own management
    lost = {n for n, c in classes.items() if c not in parents and n not in skipped}
    assert not lost, f"rules written and in no listing: {sorted(lost)}"
    assert set(PORTS.values()) <= set(listed)
    assert set(listed) == set(judge_listing.written())
    judged = {name for name, one in listed.items() if one.lacks is None}
    assert judged == set(jb.rules())
    for name in set(listed) - judged:
        assert listed[name].why and listed[name].lacks in judge_listing.FED_BY
        if listed[name].lacks is not Lacks.FROZEN:
            assert judge_catalogue.refusal(name) == listed[name].why
    frozen = {name for name, one in listed.items() if one.lacks is Lacks.FROZEN}
    assert frozen == set(search_door.names()) and len(frozen) == 9


def test_a_rule_neither_judged_nor_refused_stops_the_listing_by_name(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """One nobody knows, and one the funds feed that the board leaves out of what it takes."""
    with pytest.raises(ValueError, match="stray_rule: neither judged"):
        judge_listing.listing(["stray_rule", "ema_cross"])
    monkeypatch.setattr(jb, "rules", lambda: ("trend blend",))
    with pytest.raises(ValueError, match="ema_cross: neither judged"):
        judge_listing.listing(["ema_cross", "trend blend"])


def test_the_listing_says_how_many_are_judged_and_what_each_class_left_needs() -> None:
    head, *lines = judge_listing.told()
    every = judge_listing.listing()
    left = Counter(one.lacks for one in every if one.lacks)
    assert head == f"LISTED {len(every)}: judged {len(every) - sum(left.values())}, " + (
        f"refused {sum(left.values())}"
    )
    assert set(left) == {Lacks.MINUTES, Lacks.OPENS, Lacks.MARKET, Lacks.WIRING, Lacks.FROZEN}
    assert lines[: len(every)] == [one.line() for one in every]
    settings = {v.spec.name for v in variants.family(rulebook.specs())}
    assert len(lines) == len(every) + len(left) + 1
    assert lines[-1].startswith(f"SETTINGS {len(settings)}: ") and "counted as a try" in lines[-1]
    assert settings <= {one.rule for one in judge_catalogue_tries.tried()}
    assert "ag07_anti: judged; machinery test, not evidence" in lines


def test_each_of_grimess_ten_is_taken_and_counted_as_a_try_and_no_refused_rule_is() -> None:
    """The ten were not in the count before; the eight and the book's rules were, so the count
    grows by the ten and by nothing else."""
    counted = {one.rule for one in judge_catalogue_tries.tried()}
    assert set(GRIMES) <= counted and set(GRIMES) <= set(jb.rules())
    assert set(jb.rules()) <= counted
    assert not counted & {"ema_9_21", "zoo_gap_fade_5m", "opening_range_breakout"}


def test_a_grimes_setup_is_held_from_its_known_bar_in_the_fund_it_fires_in() -> None:
    """AG-10's known answer (tests/unit/test_grimes.py): two bars thrust, two hold its top third,
    the next trades over their high: in from that bar to
    the one that falls through its stop, a ninth, in that fund alone."""
    rows: list[tuple[float, float, float, float]] = [
        (100.0, 100.7, 99.6, 100.3),
        (100.3, 100.7, 99.6, 100.0),
    ] * 30
    rows += [(100.3, 103.2, 99.9, 102.8), (102.8, 105.7, 102.4, 105.3)]
    rows += [(105.3, 105.5, 104.6, 104.9), (104.9, 105.4, 104.5, 105.2), (105.2, 106.4, 105, 106.2)]
    rows += [(106.2, 107.2, 106.0, 107.0), (107.0, 107.1, 95.0, 96.0)]
    fires = [
        Bar(day, Decimal(str(o)), Decimal(str(h)), Decimal(str(lo)), Decimal(str(c)), 1)
        for day, (o, h, lo, c) in zip(_days(67), rows, strict=True)
    ]
    flat = [Bar(b.day, *(Decimal(100),) * 4, 1) for b in fires]
    funds = [fires if n in (3, 9) else flat for n in range(10)]
    want = np.zeros((67, 10), dtype=np.int64)
    want[64:66, 3] = FULL // 9
    assert np.array_equal(judge_catalogue.decided("ag10_high_tight_flag", funds), want)


def test_a_rule_that_reads_a_line_over_spy_is_refused_and_never_shown_another_fund_for_it() -> None:
    """Mansfield's divides by the S&P 500. None of the ten kinds' funds is that index, so the whole
    US market's fund is never read in its place: the rule waits for a row with SPY of its own."""
    assert "ratio bars" in (judge_catalogue.refusal("mansfield_rs_momentum") or "")
    with pytest.raises(judge_catalogue.Unfed, match="mansfield_rs_momentum is refused"):
        judge_catalogue.decided("mansfield_rs_momentum", _funds(np.full((400, 10), 100)))


@pytest.mark.parametrize("name", judge_strategies.OTHER_FOUR)
def test_the_boards_other_four_decide_as_their_own_functions_say(name: str) -> None:
    """At every close, or, for one its author ran at month-ends, as last decided at a month's
    last session; the prices stopping mid-month are no month's end."""
    closes = _wander(890)
    got = judge_catalogue.decided(name, _funds(closes))
    dates = np.array(_days(890), dtype="datetime64[D]")
    raw = judge_strategies.OTHER_FOUR[name](closes * 100, dates)
    if name != "risk-balanced holding":
        assert np.array_equal(got, raw) and got.any()
        return
    ends = np.flatnonzero(np.diff(dates.astype("datetime64[M]")).astype(int))
    for day in range(ends[0], 890):
        assert np.array_equal(got[day], raw[ends[ends <= day][-1]])
    assert got[-1].any()  #: held from the last month end, the prices stopping inside a month


def test_the_other_four_are_shown_over_at_least_forty_month_ends(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """RB-741: a rule reading 36 monthly changes holds nothing on two years of prices; and the
    check passes for a rule that changes at month ends alone, as well as for today's."""
    asked, shown = judge_catalogue.decided, dict[str, int]()

    def seen(name: str, funds: list[list[Bar]]) -> Grid:
        """The decisions asked for, the month ends of their prices counted."""
        months = [(bar.day.year, bar.day.month) for bar in funds[0]]
        shown[name] = sum(a != b for a, b in zip(months, months[1:], strict=False))
        return asked(name, funds)

    monkeypatch.setattr(judge_catalogue, "decided", seen)
    for name in judge_strategies.OTHER_FOUR:
        test_the_boards_other_four_decide_as_their_own_functions_say(name)
    assert set(shown) == set(judge_strategies.OTHER_FOUR)
    assert min(shown.values()) >= 40, f"month ends shown: {shown}"

    daily = judge_strategies.OTHER_FOUR["risk-balanced holding"]

    def monthly(closes: Grid, dates: NDArray[np.datetime64]) -> Grid:
        """The same rule moving at month ends alone, as last decided at one."""
        held, months = daily(closes, dates), dates.astype("datetime64[M]")
        last = np.append(months[1:] != months[:-1], False)
        at = np.maximum.accumulate(np.where(last, np.arange(len(dates)), -1))
        return np.where(at[:, None] < 0, 0, held[at])

    monkeypatch.setitem(judge_strategies.OTHER_FOUR, "risk-balanced holding", monthly)
    test_the_boards_other_four_decide_as_their_own_functions_say("risk-balanced holding")


def test_no_newly_fed_rule_reads_a_later_day() -> None:
    """Decisions on the first days are the same with the later days unseen, at cuts on both sides
    of a month's end."""
    funds, days = _funds(_wander(420)), _days(420)
    turn = days.index(date(2021, 2, 1))  #: a Monday, the month before ending on the Friday
    for name in (*GRIMES, *judge_strategies.OTHER_FOUR):
        whole = judge_catalogue.decided(name, funds)
        for cut in (turn - 5, turn - 1, turn, turn + 1, turn + 9):
            seen = judge_catalogue.decided(name, [bars[:cut] for bars in funds])
            assert np.array_equal(seen, whole[:cut]), (name, cut)
