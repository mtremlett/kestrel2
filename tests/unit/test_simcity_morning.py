"""simcity's morning after a day apart: the desk's own repair, alone and in a day lived whole."""

from __future__ import annotations

import sys
from dataclasses import replace
from datetime import UTC, date, datetime, time
from decimal import Decimal
from itertools import pairwise
from pathlib import Path
from typing import Any
from unittest.mock import Mock

import pytest
from test_simcity import RATES, ROOM, SHORT

from desk import (
    book,
    book_parts2,
    halt,
    kill,
    orders,
    placing,
    placing_parts,
    running_parts,
    simcity,
    simcity_world,
)
from desk.broker import Fault
from desk.running_notes import RECOVERED, notes
from desk.running_parts import UNRESTED
from desk.simcity_census import Census

sys.path.insert(0, str(Path(__file__).parents[1] / "scenes"))  #: the scenes' rehearsal data
from rehearsal import LINES, SESSIONS  # noqa: E402  the path above comes first


def _held(root: Path, monkeypatch: pytest.MonkeyPatch) -> simcity._Life:
    """A world whose desk holds four shares of its first line under the stop its buy came with."""
    monkeypatch.setattr(simcity_world, "FAULTY", 10**9)
    life = simcity._Life(root, SHORT, ROOM, RATES, 0, Census(simcity.PATH))
    buy = orders.Order(BUY, LINES[0], 4, Decimal(50), Decimal(1), Decimal(1))
    life.pretend.open(SESSIONS[1])
    book_parts2.rest(root, buy)
    life.pretend.place(buy)
    book.collect(root, life.pretend)
    life.caused.append(simcity.UNSTOPPED)
    return life


BUY = f"{SESSIONS[1]:%Y%m%d}-rsi2_pullback-{LINES[0].symbol}"


def test_a_stop_cancelled_by_hand_is_put_back_the_next_morning_by_the_desks_own_recovery(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RB-666: SimCity put it back itself, or one time in eight never, so a stop stayed off for
    weeks though the live desk's next step rests it again (running._clean, recover)."""
    life = _held(tmp_path, monkeypatch)
    door, line, days = life.pretend, LINES[0].symbol, SESSIONS[2:4]
    rested, seen = door.resting_stops(), list[object]()
    monkeypatch.setattr(life, "live", lambda _: seen.append(door.stops()))
    simcity._unstopped(life, SESSIONS[1])
    assert seen == [()] and not door.stops(), "the day itself is lived with no stop"
    assert simcity_world.put_right(life, days[0]) == (f"{line} left under one stop for 4 shares",)
    assert door.resting_stops() == rested, "another level, or other shares"
    assert simcity_world.put_right(life, days[1]) == (), "an account that is the book is left alone"
    door._stops[line] = replace(door._stops[line], shares=1)
    assert simcity_world.put_right(life, days[1]) == (f"{line} left under one stop for 4 shares",)
    assert door.resting_stops() == rested, "the new stop went with the old one it replaced"
    door.inject(line, 5)
    assert not any(
        line in w for w in simcity_world.put_right(life, days[1])
    ), "his shares, not ours"
    assert door.resting_stops() == rested


def test_a_day_lived_whole_with_its_stop_cancelled_ends_with_the_stop_back_the_next_morning(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RB-666: nothing stood in for: the day is the desk's own, its record says the book is not the
    broker's, and the market's next opening finds the stop resting as it was."""
    life = _held(tmp_path, monkeypatch)
    door, line = life.pretend, LINES[0].symbol
    life.live(SESSIONS[1])
    shares, level = door.resting_stops()[line]
    simcity.morning(life, SESSIONS[2])
    simcity._unstopped(life, SESSIONS[2])
    assert line in life.records[-1].mismatches and life.records[-1].profit is None
    assert line not in door.resting_stops(), "put back within the day it was lost"
    simcity.morning(life, SESSIONS[3])
    assert door.resting_stops()[line][0] == shares, "still bare the next morning"
    assert 0 <= level - door.resting_stops()[line][1] < Decimal("0.01"), "a price the broker takes"
    life.live(SESSIONS[3])
    assert line not in life.records[-1].mismatches, "one day apart, not two"


def test_a_repair_that_asks_for_the_wrong_shares_rests_them_and_is_named_the_next_day(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The pretend broker rests what the desk asks for, never its own count: a repair for too few
    shares leaves the line apart, where a wire that mended it unasked would call it right."""
    life = _held(tmp_path, monkeypatch)
    door, line = life.pretend, LINES[0].symbol
    door.cancel_stop(line)
    due = running_parts._due

    def short(*told: Any) -> tuple[placing.Stop | None, ...]:
        return tuple(s and s._replace(shares=s.shares - 1) for s in due(*told))

    monkeypatch.setattr(running_parts, "_due", short)
    simcity_world.put_right(life, SESSIONS[2])
    assert door.stops() == ((line, 3),), "the broker's own count, not the desk's"
    monkeypatch.setattr(running_parts, "_due", due)
    assert simcity_world.put_right(life, SESSIONS[3]) and door.stops() == ((line, 4),)


def test_a_stop_put_back_is_tried_against_that_same_day_and_none_is_put_back_for_shares_sold(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The market opens before the repair, so the day's bar must still meet the stop put back."""
    life = _held(tmp_path / "met", monkeypatch)
    door, line, on = life.pretend, LINES[0].symbol, SESSIONS[2]
    level = door.resting_stops()[line][1]
    door.cancel_stop(line)
    door._bars[line, on] = replace(door._bars[line, on], low=level - 1)
    door.open(on)
    simcity_world.put_right(life, on)
    assert not door.stops() and line not in dict(door.holdings()), "bare for the day it was mended"
    sold = _held(tmp_path / "sold", monkeypatch)
    sold.pretend.cancel_stop(line)
    sold.pretend.place(orders.Sale("20240101-rsi2_pullback-x", LINES[0], 4))
    simcity_world.put_right(sold, on)
    assert not sold.pretend.stops(), "a stop put back for shares no longer held"


def test_a_new_stop_the_broker_refuses_leaves_the_old_one_resting(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    life = _held(tmp_path, monkeypatch)
    door, line = life.pretend, LINES[0].symbol
    door._stops[line] = replace(door._stops[line], shares=1)
    monkeypatch.setattr(door, "put_stop_back", Mock(side_effect=ValueError("the broker says no")))
    (said,) = simcity_world.put_right(life, SESSIONS[2])
    assert UNRESTED in said and door.stops() == ((line, 1),), "the wire took the old stop away"


def test_a_desk_that_rests_a_new_stop_and_never_cancels_the_old_is_told_of_two(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The desk's own cancel is what ends the stop it replaced; the wire never does it for it."""
    life = _held(tmp_path, monkeypatch)
    door, line = life.pretend, LINES[0].symbol
    door._stops[line] = replace(door._stops[line], shares=1)
    monkeypatch.setattr(placing.Paper, "_ended", lambda *_: placing_parts.Ended({}))
    said = simcity_world.put_right(life, SESSIONS[2])
    assert any("nothing put right: two stops rest" in words for words in said), said


def test_a_switch_that_fails_its_drill_leaves_the_line_bare_and_says_so(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    life = _held(tmp_path, monkeypatch)
    life.pretend.cancel_stop(LINES[0].symbol)
    broke = Mock(side_effect=kill.Failed("the drill broke: a buy went"))
    monkeypatch.setattr(kill, "drill", broke)
    (said,) = simcity_world.put_right(life, SESSIONS[2])
    assert "nothing put right" in said and "a buy went" in said and not life.pretend.stops()
    assert [n.words for n in notes(tmp_path) if n.what == RECOVERED] == [said]


def test_a_stop_the_broker_will_not_rest_is_named_every_morning_until_it_does(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RB-666: SimCity's mended morning hides nothing: a recovery that fails leaves the line
    bare and says so each day, in what it gives and in the desk's own notes."""
    life = _held(tmp_path, monkeypatch)
    door, line = life.pretend, LINES[0].symbol
    door.cancel_stop(line)
    with monkeypatch.context() as broken:
        broken.setattr(door, "put_stop_back", Mock(side_effect=ValueError("the broker says no")))
        for on in SESSIONS[2:5]:
            (said,) = simcity_world.put_right(life, on)
            assert said.startswith(f"{line} {UNRESTED}") and "the broker says no" in said
            assert not door.stops()
            told = [n.words for n in notes(tmp_path) if (n.what, n.at.date()) == (RECOVERED, on)]
            assert len(told) == 1 and said in told[0], "a day it was not named"
    assert simcity_world.put_right(life, SESSIONS[5]) and door.stops() == ((line, 4),)


@pytest.mark.parametrize(
    "fault", ["", "the broker says no", "the drill broke", "a share short", "nothing done"]
)
def test_a_morning_whose_repair_fails_breaks_the_worlds_promise_and_one_that_does_not_keeps_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    """A refusal said only in the desk's own notes would leave the night green: it is a promise
    of the world's, broken, so the night is red by its name."""
    life = _held(tmp_path, monkeypatch)
    life.live(SESSIONS[1])
    simcity.morning(life, SESSIONS[2])
    simcity._unstopped(life, SESSIONS[2])
    if fault == "the broker says no":
        monkeypatch.setattr(life.pretend, "put_stop_back", Mock(side_effect=ValueError(fault)))
    if fault == "the drill broke":
        monkeypatch.setattr(kill, "drilled", lambda *_: False)
        monkeypatch.setattr(kill, "drill", Mock(side_effect=kill.Failed(fault)))
    if fault == "a share short":
        due = running_parts._due
        short = lambda *a: tuple(s and s._replace(shares=s.shares - 1) for s in due(*a))  # noqa: E731
        monkeypatch.setattr(running_parts, "_due", short)
    if fault == "nothing done":
        words = f"{LINES[0].symbol} left under one stop for 4 shares"
        monkeypatch.setattr(simcity_world, "recover", lambda *_: (words,))
    simcity.morning(life, SESSIONS[3])
    (kept,) = (k for words, k in life.kept.items() if "morning's repair" in words)
    assert kept is (fault == "")


def test_a_worlds_morning_after_a_day_apart_is_given_to_the_desks_recovery_and_no_other(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    life = simcity._Life(tmp_path, SHORT, ROOM, RATES, 4, Census(simcity.PATH))
    asked, lived = list[date](), life.live
    apart = SESSIONS[3]

    def live(on: date) -> object:
        record = lived(on)
        if on == apart:
            record = life.records[-1] = replace(record, mismatches=("XXX",), profit=None)
        return record

    monkeypatch.setattr(life, "live", live)
    mended = simcity_world.put_right  #: the desk's own, on a day apart by a door's fault too

    def told(life: simcity._Life, on: date) -> tuple[str, ...]:
        asked.append(on)
        return mended(life, on)

    monkeypatch.setattr(simcity_world, "put_right", told)
    simcity._live(life)
    assert asked == [after.day for r, after in pairwise(life.records) if r.mismatches]
    assert apart in {r.day for r in life.records if r.mismatches}
    assert len(asked) >= 2, "no day apart but the one planted: the door's own faults unlived"


def test_a_gap_halt_in_a_world_is_lifted_by_its_operator_after_the_day(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """World 74, 25 Dec: a gap halt stood for weeks, and every one-line test after it failed."""
    monkeypatch.setattr(simcity_world, "FAULTY", 10**9)
    on = sorted({b.day for bars in SHORT.values() for b in bars})[30]
    at = datetime.combine(on, time(7), UTC)
    lives = {}
    for name, why in (("free", None), ("gap", halt.gap_why("x-stop", "8.01")), ("hand", "hand")):
        root = tmp_path / name
        root.mkdir()
        life = lives[name] = simcity._Life(root, SHORT, ROOM, RATES, 0, Census(simcity.PATH))
        if why:
            by = halt.GAP_CALLER if name == "gap" else halt.OPERATOR
            halt.call(root, at, why, by=by, his=True)
        life.pretend.open(on)
        life.live(on)
    assert lives["free"].pretend.buys > 0, "the control day buys"
    assert lives["gap"].pretend.buys == 0, "the gap halt stops its own day"
    root = tmp_path / "gap"
    assert not halt.in_force(root), "the gap halt still stands after its day"
    (lifted,) = halt.kept(root)
    assert lifted.lifted is not None and lifted.lifted[2] == halt.OPERATOR
    assert lifted.lifted[0].date() == on and lifted.lifted[0] > at, "lifted when the day ended"
    assert [h.why for h in halt.in_force(tmp_path / "hand")] == ["hand"], "other kinds stand"


@pytest.mark.parametrize("new_stray", [False, True])
def test_a_stray_held_over_its_shut_market_carries_its_planted_cause_and_a_new_stray_does_not(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, new_stray: bool
) -> None:
    """World 74, ERNS, Easter Monday 2020: 21 planted strays could not be sold, London shut,
    and the night called the day unplanted, a desk fault, on 25 Dec."""
    monkeypatch.setattr(simcity_world, "FAULTY", 10**9)
    life = simcity._Life(tmp_path, SHORT, ROOM, RATES, 0, Census(simcity.PATH))
    days = [on for _, on, _ in simcity._sessions(life)]
    planted, shut = days[1], days[2]
    lines = {x.symbol: x for x in life.market}
    for symbol, closed in (("L01", (planted, shut)), ("L02", (shut,))):
        bars = life.market[lines[symbol]]
        life.market[lines[symbol]] = tuple(b for b in bars if b.day not in closed)
        for d in closed:
            life.pretend._bars.pop((symbol, d))  #: its market shut: the broker has no bar
    for d in days[:3]:
        life.census.now(simcity.DAY)
        simcity_world.morning(life, d)
        if d == planted:
            life.census.now(simcity.BEHIND)
            life.pretend.inject("L01", 21)
        if d == shut and new_stray:
            life.pretend.inject("L02", 5)  #: nothing planted it: still a desk's day
        life.live(d)
    assert "L01" in life.records[2].mismatches, life.records[2]
    want = simcity.DAY if new_stray else simcity.BEHIND
    assert life.caused[2] == want, life.caused


def test_a_day_apart_only_for_a_strangers_shares_names_the_stranger_though_their_sale_stranded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """World 84, MSTR, 25 Jun 2019 (deep night of 26 Dec 2026): the desk took in a stranger's 40
    shares and sold them, the sale stranded, the desk restarted and sold them again, ending the
    day flat as the broker was; the day was apart only for the shares it took in, and the night
    named it STRAND, a new row, and went red."""
    monkeypatch.setattr(simcity_world, "FAULTY", 10**9)
    life = simcity._Life(tmp_path, SHORT, ROOM, RATES, 0, Census(simcity.PATH))
    days = [on for _, on, _ in simcity._sessions(life)]
    for d in days[:2]:
        life.census.now(simcity.DAY)
        simcity_world.morning(life, d)
        if d == days[1]:
            life.census.now(simcity.BEHIND)
            life.pretend.inject("L01", 21)
            life.pretend._faults["L01"] = Fault.STRAND  #: the stranger's sale is left working
        life.live(d)
    assert life.pretend.met[Fault.STRAND] == 1, "the stranger's sale never stranded"
    assert book.positions(life.desk).get("L01", 0) == dict(life.pretend.holdings()).get("L01", 0)
    assert "L01" in life.records[1].mismatches, life.records[1]
    assert life.caused[1] == simcity.BEHIND, life.caused
