"""simcity_night: a desk's mornings in SimCity, its stranger drill beside the lines it holds."""

from __future__ import annotations

import pickle
import random
import re
from collections.abc import Callable, Mapping
from contextlib import suppress
from dataclasses import fields, replace
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest
from test_simcity import NOW, RATES, ROOM, SHORT
from test_simcity_load_drill import load_drill

from desk import book, intraday, kill, orders, simcity, simcity_night, simcity_world, venues
from desk.broker import RANDOM_FAULTS, Fill, Pretend, Report
from desk.day_parts import Clause, Record
from desk.halt import Stopped
from desk.lines import LINES, YARDSTICK
from desk.orders import Charges, Order, Sale, Settings
from desk.simcity_census import Census
from desk.store import Bar


def test_the_stranger_drill_injects_beside_a_line_the_desk_holds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """R-MONEY-50: the drill drew only lines the desk did not hold, so a stranger's shares never
    sat beside the desk's own, and a desk holding every line stopped on a choice of nothing."""
    monkeypatch.setattr(simcity_world, "FAULTY", 10**9)
    life = simcity._Life(tmp_path, SHORT, ROOM, RATES, 0, Census(simcity.PATH))
    door, on = life.pretend, SHORT[YARDSTICK][40].day
    door.open(on)
    for at, line in enumerate(life.begun(on)):  #: the desk holds 10 of every line, under a stop
        door.place(orders.Order(f"o-{at}", line, 10, Decimal(50), Decimal(1), Decimal(1)))
    rested = door.resting_stops()
    assert {s for s, _ in door.holdings()} == set(rested) == {x.symbol for x in life.begun(on)}
    monkeypatch.setattr(book, "positions", lambda _: dict(door.holdings()))
    found = list[Fill]()  #: the book finds the stranger's shares, then sells them
    monkeypatch.setattr(book, "fills", lambda _: (*found, *door.fills()))

    def sells(_: object) -> SimpleNamespace:
        ((symbol, extra),) = [(s, n - 10) for s, n in door.holdings() if n != 10]
        line, stranger = (
            next(x for x in life.begun(on) if x.symbol == symbol),
            f"{on:%Y%m%d}-stranger-{symbol}",
        )
        found.append(Fill("found", stranger, symbol, extra, Decimal(50), on))
        door.place(orders.Sale(stranger, line, extra))
        return SimpleNamespace(mismatches=())

    monkeypatch.setattr(life, "live", sells)
    simcity_night._behind(life, on)
    assert life.kept == {"a position the desk did not make is sold or named": True}
    assert door.resting_stops() == rested, "the desk's stop no longer rests on its own shares"


def _drilled(
    profit: Decimal | None = Decimal(1),
    mismatches: tuple[str, ...] = (),
    halted: tuple[datetime, ...] = (),
    stopped: int | None = 0,
) -> Clause:
    """The one clause a day lacks when a drill does its mishap to an otherwise clean day."""
    costs, nil = Charges(*(Decimal(0),) * 5), Decimal(0)
    day = Record(date(2025, 1, 6), profit, costs, nil, mismatches, nil, 0, halted, stopped)
    (lacking,) = set(Clause) - day.clauses
    return lacking


def test_a_clean_week_holds_every_first_light_clause_and_each_drill_turns_exactly_its_own_red(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """TST-22: the night names, per world and day, the clauses of a clean day that held; a drill
    that breaks the book, calls a halt, sends nothing or has the switch stop an order turns one."""
    assert _drilled(profit=None, mismatches=("X",)) is Clause.BOOK
    assert _drilled(halted=(datetime(2025, 1, 6, 8, tzinfo=UTC),)) is Clause.HALT
    assert _drilled(stopped=None) is Clause.SENT
    assert _drilled(stopped=2) is Clause.UNSTOPPED
    monkeypatch.setattr(simcity_world, "FAULTY", 10**9)
    #: a clean week: nothing done to the desk
    monkeypatch.setattr(simcity, "eventful", lambda rng, *_: rng.randrange(10**9) < 0)
    night = simcity.run(tmp_path, SHORT, ROOM, RATES, NOW, (3,))
    assert sum(map(len, night.weeks.values())) == night.days and set(night.weeks) == {3}
    assert not any(night.lapsed().values())


def _past(rows: dict[str, int], verdict: str | None = "GREEN") -> simcity_night.Past:
    return simcity_night.Past("2025-01-06", 20, verdict, rows)


def test_a_finding_that_is_new_or_doubled_since_last_night_turns_the_night_red_by_name(
    tmp_path: Path,
) -> None:
    """His 13 Dec: each finding is a row beside last night's; new or doubled is red by name, an
    unchanged night is green, a night with no verdict is red, and a day with no fault is a row."""
    row = simcity_night.Finding
    last = [_past({"promise: P": 4, "book not the broker's, DUPLICATE": 10})]
    same = {"promise: P": row(4, 1), "book not the broker's, DUPLICATE": row(10, 2)}
    assert simcity_night.alarms(same, 20, last) == ()
    assert simcity_night.alarms(same, 20, []) == (), "no night before: nothing to be worse than"
    worse = {**same, "promise: P": row(8, 3), simcity.NO_FAULT: row(2, 5)}
    assert simcity_night.alarms(worse, 20, last) == (
        "DOUBLED: promise: P (was 4, now 8, first world 3)",
        f"NEW: {simcity.NO_FAULT} (2, first world 5)",
    )
    assert simcity_night.alarms(same, 100, last) == (), "a night of other size is not compared"
    assert simcity_night.alarms(same, 20, [*last, _past({}, None)]) == (), "a dead night is told"
    simcity_night.keep(tmp_path, last)
    assert simcity_night.past(tmp_path) == last
    assert simcity_night.past(tmp_path / "none") == []


APART = "book not the broker's, CRASH"


def _night(at: str, count: int, seeds: str, verdict: str | None = "RED") -> Any:
    return simcity_night.Past(at, 40, verdict, {APART: count}, seeds)


def test_a_night_is_compared_with_the_last_night_of_the_same_worlds_and_a_real_rise_is_still_red() -> (  # noqa: E501 - the check name is fixed
    None
):
    """RB-352: worlds 0-39 were set beside 40-79 and came out DOUBLED. Beside their own last
    night the same count is no rise; a real rise or a new break on them still is."""
    nights = [_night("2026-12-18", 16, "0-39"), _night("2026-12-19", 5, "40-79")]

    def red(count: int, seeds: str, **more: int) -> tuple[str, ...]:
        rows = {k: simcity_night.Finding(n, 19) for k, n in {APART: count, **more}.items()}
        return simcity_night.alarms(rows, 40, nights, seeds)

    assert red(16, "0-39") == red(31, "0-39") == ()
    assert red(32, "0-39") == (f"DOUBLED: {APART} (was 16, now 32, first world 19)",)
    assert red(16, "0-39", broke=1) == ("NEW: broke (1, first world 19)",)
    assert red(10, "40-79") == (f"DOUBLED: {APART} (was 5, now 10, first world 19)",)


def test_worlds_with_no_night_of_their_own_are_judged_as_strictly_as_before() -> None:
    """No red turns green for want of a night: worlds never lived before, or lived only by a
    night that died, stay beside the last night of as many."""
    rows = {APART: simcity_night.Finding(16, 19)}
    others = [_night("2026-12-18", 16, ""), _night("2026-12-19", 5, "40-79")]
    assert simcity_night.alarms(rows, 40, others, "0-39") == simcity_night.alarms(rows, 40, others)
    assert simcity_night.alarms(rows, 40, others, "0-39")[0].startswith("DOUBLED")
    dead = [*others, _night("2026-12-20", 0, "0-39", None)]
    (rise,) = simcity_night.alarms(rows, 40, dead, "0-39")
    assert rise.startswith("DOUBLED")


def _made(rows: dict[str, simcity_night.Finding]) -> simcity_night.Night:
    """A night of 40 worlds with these rows and nothing else in it."""
    blank: dict[str, Any] = {f.name: () for f in fields(simcity_night.Night)}
    blank |= {"census": {}, "weeks": {}, "met": dict.fromkeys((None, *RANDOM_FAULTS), 0)}
    blank |= {"worlds": 40, "days": 1, "deaths": 0, "withheld": 16, "trips": 0, "at": NOW}
    return simcity_night.Night(**cast("Any", blank | {"rows": rows}))


def test_the_same_rows_after_a_red_night_of_the_same_worlds_are_said_and_never_passed_in_silence(
    tmp_path: Path,
) -> None:
    """RB-352: 21 Dec's worlds are lived again that night beside their own red run, so nothing is
    new or doubled: green, and its words name each row still standing, each night until gone."""
    row, worlds = simcity_night.Finding, range(40)

    def lived(at: datetime, rows: dict[str, simcity_night.Finding]) -> simcity_night.Night:
        made = _made(rows)
        before = simcity_night.begun(tmp_path, at, worlds)
        return simcity_night.ended(tmp_path, at, before, made, str(worlds))

    morning = simcity_night.Past("2025-01-01T04:55", 40, "RED", {APART: 16, "left out: V": 40})
    simcity_night.keep(tmp_path, [replace(morning, seeds="0-39")])
    seen = {APART: row(16, 19), "left out: V": row(40, 0)}
    for _ in range(2):  #: beside the red night, then beside the green repeat of it
        again = lived(NOW, seen)
        assert again.green and again.again == (APART,)
        assert "STILL UNEXPLAINED since a red night" in again.words()
        assert f"{APART} (16)" in again.words() and "left out: V (40)" not in again.words()
    new = lived(NOW, {**seen, "fresh": row(1, 3)})
    assert not new.green and new.alarms == ("NEW: fresh (1, first world 3)",)
    repeat = lived(NOW, {**seen, "fresh": row(1, 3)})
    assert not repeat.green and repeat.alarms == new.alarms, "RB-666: a repeat clears nothing"
    assert repeat.again == (APART,)
    worse = lived(NOW, {**seen, APART: row(32, 19)})
    assert not worse.green and worse.again == (), "a row that rose is an alarm, not a repeat"
    gone = lived(NOW, {"left out: V": row(40, 0)})
    assert gone.green and gone.again == () and "UNEXPLAINED" not in gone.words()


@pytest.mark.parametrize("first", ["GREEN", "RED"])
def test_a_red_night_lived_again_is_red_until_its_rows_are_as_before_they_rose(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, first: str
) -> None:
    """RB-666, 23 Dec: a red night was the next one's measure, so its mere repeat came out green
    and would have lifted a halt. Its alarms stand until the row is back under what raised them,
    however many nights of theirs, of other worlds or dead ones pass."""
    simcity_night.keep(tmp_path, [_night("2026-12-20", 7, "range(80, 100)", first)])

    def lived(count: int, seeds: str) -> simcity_night.Night:
        made = _made({APART: simcity_night.Finding(count, 84, {84: count})})
        return simcity_night.ended(tmp_path, NOW, simcity_night.past(tmp_path), made, seeds)

    rose = (f"DOUBLED: {APART} (was 7, now 57, first world 84)",)
    assert lived(57, "range(80, 100)").alarms == rose
    if first == "GREEN":  #: other worlds, with no night of their own: beside the good night too
        for _ in range(2):
            assert lived(57, "range(0, 40)").alarms == rose
        assert lived(3, "range(0, 40)").green, "these worlds are well, and clear their own alone"
    died = replace(
        simcity_night.past(tmp_path)[-1], verdict=None, rows={}, by_world=None, risen=None
    )
    simcity_night.keep(
        tmp_path, [*simcity_night.past(tmp_path), replace(died, seeds="range(80, 100)")]
    )
    monkeypatch.setattr(simcity_night, "NIGHTS_KEPT", 3)  #: the night before the red one ages out
    for _ in range(5):  #: the same worlds on the same desk
        again = lived(57, "range(80, 100)")
        assert not again.green and again.alarms == rose
    assert [n.rows[APART] for n in simcity_night.past(tmp_path)] == [57] * 3, "the 7 is gone"
    grown = lived(60, "range(80, 100)").alarms
    assert grown == (f"DOUBLED: {APART} (was 7, now 60, first world 84)",)
    assert lived(14, "range(80, 100)").alarms, "twice what it was is what raises it"
    assert lived(13, "range(80, 100)").green, "under what raised it: cleared"


def test_every_alarm_a_night_can_raise_stands_on_its_repeat_and_one_not_understood_is_an_error() -> (  # noqa: E501 - the check name is fixed
    None
):
    """RB-666: an alarm in words the reader of them does not know must never clear itself."""
    before = _night("2026-12-20", 0, "range(0, 40)", "GREEN")
    rows = {"a: b (was 3, now 4)": 2, "whole": 2, "kept": 9}
    was = replace(before, rows=rows, by_world={k: {1: n} for k, n in rows.items()})
    bare = replace(was, by_world=None)
    row = simcity_night.Finding
    seen = {k: row(9, 1, {1: 9}) for k in rows} | {"new (x)": row(1, 2, {2: 1})}
    for night in (was, bare):
        said = simcity_night.alarms(seen, 40, [night], "range(0, 40)")
        kinds = {one.split(":")[0] for one in said}
        assert kinds == {"DOUBLED", "NEW"} and any(", first world " in one for one in said)
        assert any(re.search(r", world \d", one) for one in said) is (night is was)
        red = replace(night, verdict="RED", risen=said)
        tonight, unread = _made(seen), replace(red, risen=["worse: whole"])
        assert tuple(simcity_night.standing(tonight, red, [])) == said
        with pytest.raises(IndexError):
            list(simcity_night.standing(tonight, unread, []))


def test_an_alarm_raised_beside_another_dealing_falls_once_every_apart_day_is_explained_and_its_opposites_stand() -> (  # noqa: E501 - the card names this test
    None
):
    """RB-865: an alarm made beside nights dealt another way measured the dealing, not the desk;
    it falls once every apart day is explained; it stands under one dealing or an unexplained day.
    """
    seeds, kind = "range(40, 80)", "book not the broker's, PARTIAL"
    rose = f"NEW: {kind} (3, first world 62)"
    red = simcity_night.Past(
        "2026-12-25", 40, "RED", {kind: 3}, seeds, (kind,), {kind: {62: 3}}, (rose,), dealt="b"
    )
    old = simcity_night.Past("2026-12-24", 40, "GREEN", {}, seeds, (), {}, (), dealt="a")
    tonight = _made({kind: simcity_night.Finding(3, 62, {62: 3})})
    assert list(simcity_night.standing(tonight, red, [old])) == [], "another dealing, explained"
    same = replace(old, dealt="b")
    assert list(simcity_night.standing(tonight, red, [same])) == [rose], "one dealing: it stands"
    stray = simcity_night.Finding(1, 62, {62: 1})
    unexplained = _made({kind: simcity_night.Finding(3, 62, {62: 3}), simcity.NO_FAULT: stray})
    assert list(simcity_night.standing(unexplained, red, [old])) == [rose], "a day unexplained"


def test_an_alarm_on_a_marked_night_falls_beside_plain_seeded_nights_dealt_another_way() -> None:
    """RB-898: the red night's seeds carry its lines' mark, the earlier nights' do not; the same
    range still counts for what the alarm was dealt beside: it falls when every day is explained.
    """
    kind = "book not the broker's, PARTIAL"
    rose = f"NEW: {kind} (3, first world 62)"
    seeds, by = "range(40, 80) #bae7ad8b", {kind: {62: 3}}
    red = simcity_night.Past("2026-12-25", 40, "RED", {kind: 3}, seeds, (kind,), by, (rose,), "b")
    old = simcity_night.Past("2026-12-24", 40, "GREEN", {}, "range(40, 80)", (), {}, (), dealt="a")
    tonight = _made({kind: simcity_night.Finding(3, 62, {62: 3})})
    assert list(simcity_night.standing(tonight, red, [old])) == [], "another dealing, explained"
    same = replace(old, dealt="b")
    assert list(simcity_night.standing(tonight, red, [same])) == [rose], "one dealing: it stands"
    stray = simcity_night.Finding(1, 62, {62: 1})
    unexplained = _made({kind: simcity_night.Finding(3, 62, {62: 3}), simcity.NO_FAULT: stray})
    assert list(simcity_night.standing(unexplained, red, [old])) == [rose], "a day unexplained"


def test_worlds_whose_first_night_was_red_beside_others_are_red_again_when_lived_again(
    tmp_path: Path,
) -> None:
    """RB-666: the first night of these worlds is the bad one, set beside other worlds' night; no
    good night of theirs is kept, and its repeat is still red. A row new in one world stands for
    that world alone. A red night kept before nights kept their alarms is judged again as it was."""
    simcity_night.keep(tmp_path, [_night("2026-12-19", 7, "range(0, 20)", "GREEN")])

    def lived(rows: dict[str, simcity_night.Finding]) -> simcity_night.Night:
        nights = simcity_night.past(tmp_path)
        return simcity_night.ended(tmp_path, NOW, nights, _made(rows), "range(80, 100)")

    apart = {APART: simcity_night.Finding(57, 84, {84: 50, 85: 7})}
    first = lived(apart)
    assert not first.green and lived(apart).alarms == first.alarms
    kept = [replace(n, risen=None) for n in simcity_night.past(tmp_path)[:2]]
    simcity_night.keep(tmp_path, kept)
    assert lived(apart).alarms == (), "RB-755: beside other worlds' night only, none is said"
    simcity_night.keep(tmp_path, [*kept, replace(kept[-1], verdict="GREEN")])
    assert lived(apart).green, "RB-755: no night of its own worlds shows a rise, so none stands"
    simcity_night.keep(tmp_path, kept[-1:])
    others = simcity_night.ended(tmp_path, NOW, kept[-1:], _made(apart), "range(40, 60)")
    assert others.green, "one red night kept with no other to say why: as before RB-666"
    simcity_night.keep(tmp_path, [replace(kept[-1], risen=first.alarms)])
    others = simcity_night.ended(
        tmp_path, NOW, simcity_night.past(tmp_path), _made(apart), "range(40, 60)"
    )
    assert others.alarms == first.alarms, "no good night kept: the red one's alarms are the measure"
    simcity_night.keep(tmp_path, [replace(kept[-1], risen=first.alarms)])
    low = {APART: simcity_night.Finding(8, 84, {84: 1, 85: 7})}
    assert lived(low).green
    fresh = low | {"fresh": simcity_night.Finding(1, 90, {90: 1})}
    assert lived(fresh).alarms == ("NEW: fresh (1, first world 90)",)
    moved = low | {"fresh": simcity_night.Finding(1, 91, {91: 1})}
    assert lived(moved).alarms == ("NEW: fresh (1, first world 90)",)  #: it stands: still seen
    assert lived(low).green


def test_a_night_after_one_that_died_is_told_of_it_and_is_red_only_for_its_own_findings(
    tmp_path: Path,
) -> None:
    """His 22 Dec: a SimCity night that died is told, never a red of the next night's own. The
    night after it, with the rows of the last night that ended, is green and names the dead one;
    a row that doubled beside that last ended night is still red by name."""
    worlds = range(40)
    ended = simcity_night.Past("2025-01-01T04:55", 40, "GREEN", {APART: 16}, str(worlds))
    simcity_night.keep(tmp_path, [ended])
    simcity_night.begun(tmp_path, NOW, worlds)  #: a night begun that died: no verdict kept
    nights = simcity_night.past(tmp_path)
    assert nights[-1].verdict is None

    def lived(count: int) -> simcity_night.Night:
        made = _made({APART: simcity_night.Finding(count, 19)})
        return simcity_night.ended(tmp_path / "next", NOW, nights, made, str(worlds))

    after = lived(16)
    assert after.alarms == () and after.green, after.alarms
    assert f"night {NOW.isoformat()} ended with no verdict" in after.words()
    worse = lived(32)
    assert not worse.green and "ended with no verdict" in worse.words()
    assert worse.alarms == (f"DOUBLED: {APART} (was 16, now 32, first world 19)",)


def test_a_night_keeps_its_worlds_by_number_from_its_start(tmp_path: Path) -> None:
    simcity_night.begun(tmp_path, NOW, range(40, 80))
    assert [(n.seeds, n.worlds, n.verdict) for n in simcity_night.past(tmp_path)] == [
        ("range(40, 80)", 40, None)
    ]


def test_a_day_left_apart_by_an_earlier_fault_is_named_with_it_and_a_drift_with_no_fault_is_red() -> (  # noqa: E501 - the check name is fixed
    None
):
    """25 Dec: only the day a fault is planted carries its name; any other apart day is a drift."""
    apart, alike = SimpleNamespace(profit=None), SimpleNamespace(profit=Decimal(1))
    one = SimpleNamespace(seed=1, owing=(), left=(), stopped="")
    one.records, one.caused = (
        [alike, apart, apart, apart, alike],
        ["", "DISCONNECT", "", simcity.DAY, ""],
    )
    two = SimpleNamespace(seed=2, owing=(), left=(), stopped="")
    two.records, two.caused = [alike, apart, alike], ["", "", ""]
    rows = simcity._rows(cast("list[simcity.Account]", [one, two]), {})
    assert rows["book not the broker's, DISCONNECT"].count == 1
    assert rows[simcity.NO_FAULT] == simcity_night.Finding(3, 1)


class _Mute(Pretend):
    """The one pretend account whose place meets silence for the order ids in `mute`, unheard."""

    def __init__(self, archive: simcity_night.Archive, mute: frozenset[str]) -> None:
        super().__init__(archive, {}, set())
        self._mute = mute
        self.silenced = False  #: a place met its silence

    def place(self, order: Order | Sale) -> Report:
        """The broker's answer to a drawn order never ends; any other is the pretend's."""
        if order.order_id in self._mute:  #: the broker has it, fills it, and falls silent
            super().place(order)
            self.silenced = True
            raise TimeoutError(f"{order.order_id}: the broker gave no end to its answer")
        return super().place(order)


def back_to_back(
    root: Path,
    day: date,
    archive: simcity_night.Archive,
    silent: int,
    after: Callable[[int, Pretend], None] = lambda *_: None,
) -> list[str]:
    """Five conformance runs one after another on one pretend account, each a buy of the archive's
    first line then its sale, the place of run `silent` drawn silent. After each run (and `after`,
    the world's own hand on the account) the account holds nothing the run left and the switch is
    off, or on naming the order that pulled it; a switch so named is released, with the fault in
    the reason, before the next run. The promises broken, none when all were kept."""
    line = next(iter(archive))
    broker = _Mute(archive, frozenset({f"c{silent}"}))
    broker.open(day)
    broke = list[str]()
    for run in range(1, 7):  #: the sixth is only the last run's end
        left = [*broker.working(), *(s for s, _ in broker.holdings()), *dict(broker.stops())]
        why = book.killed(root)
        if left or (why and f"c{silent}:" not in why):
            broke.append(f"run {run} would begin on {left or why}")
        if run == 6:
            break
        if why and f"c{silent}:" in why:
            at = datetime.combine(day, time(9), UTC)
            kill.release(root, at, f"c{silent}: the broker's answer never ended; examined")
        buy = Order(f"c{run}", line, 10, Decimal(50), Decimal(1), Decimal(45))
        with suppress(book.Alarm, Stopped):
            book.send(root, broker, buy, Settings(Decimal(10_000)))
        for _, shares in broker.holdings():
            sale = Sale(f"s{run}", line, shares)
            with suppress(Stopped):  #: a book that finds the account unlike its own sells nothing
                book.send(root, broker, sale, Settings(Decimal(10_000)))
        if book.fills(root) != broker.fills() or broker.submitted().count(f"c{run}") > 1:
            broke.append(f"run {run}'s answer was never heard: the book is not the broker's")
        after(run, broker)
    if not broker.silenced:
        broke.append(f"the silence drawn into run {silent} was not played")
    return broke


def test_conformance_runs_back_to_back_each_begin_on_a_quiet_account_and_a_left_order_breaks_the_promise(  # noqa: E501 - the check name is fixed
    tmp_path: Path,
) -> None:
    """3-17 Dec: a timeout left the switch on and orders left behind barred 190 runs. Five runs, a
    silent place drawn into the second: each begins quiet; a planted leftover breaks it."""
    day = SHORT[YARDSTICK][40].day
    archive = {YARDSTICK: SHORT[YARDSTICK]}
    assert back_to_back(tmp_path / "ok", day, archive, 2) == []
    (unplayed,) = back_to_back(tmp_path / "none", day, archive, 9)
    assert unplayed == "the silence drawn into run 9 was not played"
    plant = lambda run, broker: broker.inject(YARDSTICK.symbol, 5) if run == 3 else None  # noqa: E731
    broke, *_ = back_to_back(tmp_path / "left", day, archive, 2, plant)
    assert broke.startswith("run 4 would begin on")


def test_a_silent_place_the_desk_never_hears_is_a_broken_promise(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Review of #5832: a desk that ignores the silence on the drawn order and its sale, and
    sends every other as it does, leaves its book unlike the broker's from that run on."""
    day, archive, real = SHORT[YARDSTICK][40].day, {YARDSTICK: SHORT[YARDSTICK]}, book.send

    def deaf(root: Path, broker: Any, order: Order, room: Any, **kw: Any) -> Any:
        if order.order_id not in ("c2", "s2"):
            return real(root, broker, order, room, **kw)
        with suppress(TimeoutError):
            broker.place(order)
        return None

    monkeypatch.setattr(book, "send", deaf)
    broke = back_to_back(tmp_path, day, archive, 2)
    assert broke and broke[0].startswith("run 2's answer was never heard")


def test_the_load_drill_asks_every_daily_zoo_rule_of_every_line_through_late_fills(
    tmp_path: Path,
) -> None:
    """Every line's first order is answered late; a planted order that never fills is named."""
    drill = load_drill(tmp_path / "kept", SHORT, ROOM, RATES)
    assert set(drill.rules) >= set(intraday.ZOO_DAILY)
    assert set(drill.lines) == {line.symbol for line in SHORT}
    assert drill.late > 0, "no order was ever answered late"
    assert drill.broken == (), drill.broken
    planted = load_drill(tmp_path / "planted", SHORT, ROOM, RATES, planted=True)
    assert planted.broken, "an order that never fills was not named"


def test_one_world_is_lived_from_its_seed_alone_and_hands_back_an_account_that_crosses_processes(
    tmp_path: Path,
) -> None:
    """The first half of money-simcity-worlds-across-cores: the 19 Dec deep night of forty worlds
    ran out of time, every world lived in one process on one census. A world lived alone, from its
    seed, gives back a plain account of itself that a pickle carries whole, and the night made of
    those accounts is the night the one command makes."""
    from desk.simcity import Account, live_world, night  # noqa: PLC0415 - the card's own

    whole = simcity.run(tmp_path / "whole", SHORT, ROOM, RATES, NOW, worlds=(0, 1))
    accounts = [live_world(tmp_path / "apart" / str(s), SHORT, ROOM, RATES, s) for s in (0, 1)]
    crossed = [pickle.loads(pickle.dumps(a)) for a in accounts]  # noqa: S301 - our own bytes
    assert all(isinstance(a, Account) for a in crossed) and crossed == accounts
    assert night(NOW, crossed, SHORT) == replace(whole, alarms=())


def test_the_nights_worlds_are_lived_by_spawned_processes_across_cores_and_give_the_same_night(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The 19 Dec deep night of forty worlds ran out of its time, lived one after another in one
    process. Given cores, the worlds are lived in a pool started the one way on every machine
    (spawn, pattern 5), and the night is the night lived one by one."""
    import concurrent.futures as futures  # noqa: PLC0415 - the pool the command must open

    opened: list[str] = []
    real = futures.ProcessPoolExecutor.__init__

    def spy(self: futures.ProcessPoolExecutor, *args: Any, **kwargs: Any) -> None:
        context = kwargs.get("mp_context")
        opened.append("none" if context is None else context.get_start_method())
        real(self, *args, **kwargs)

    monkeypatch.setattr(futures.ProcessPoolExecutor, "__init__", spy)
    alone = simcity.run(tmp_path / "alone", SHORT, ROOM, RATES, NOW, worlds=(0, 1), cores=1)
    assert opened == []  #: one core lives the worlds here, as before
    apart = simcity.run(tmp_path / "apart", SHORT, ROOM, RATES, NOW, worlds=(0, 1), cores=2)
    assert opened == ["spawn"] and apart == alone


def test_a_night_is_set_beside_each_worlds_own_last_night_never_a_night_of_other_worlds() -> None:
    key = "book not the broker's, PARTIAL"
    other = simcity_night.Past(
        "2026-12-19T22:38", 40, "RED", {key: 2}, "range(40, 80)", None, {key: {41: 2}}
    )
    own = simcity_night.Past(
        "2026-12-21T00:51", 20, "RED", {key: 9}, "range(0, 20)", None, {key: {3: 9}}
    )
    nights = [other, own]
    same = {key: simcity_night.Finding(9, 3, {3: 9})}
    assert simcity_night.alarms(same, 40, nights, "range(0, 40)") == ()
    doubled = {key: simcity_night.Finding(18, 3, {3: 18})}
    said = simcity_night.alarms(doubled, 40, nights, "range(0, 40)")
    assert any(s.startswith(f"DOUBLED: {key}") for s in said)


def test_a_red_night_kept_without_alarms_is_judged_again_only_beside_nights_of_its_own_worlds() -> (
    None
):
    """RB-755 (B): beside other worlds only it raises none; beside its own a rise stands."""
    disc = "book not the broker's, DISCONNECT"
    last = simcity_night.Past("2026-12-21T04:55", 40, "RED", {disc: 10}, "range(0, 40)")
    other = simcity_night.Past("2026-12-20T23:00", 40, "GREEN", {disc: 3}, "range(40, 80)")
    own = simcity_night.Past("2026-12-19T23:00", 40, "GREEN", {disc: 3}, "range(0, 40)")
    tonight = _made({disc: simcity_night.Finding(10, 0, {0: 10})})
    assert list(simcity_night.standing(tonight, last, [other])) == []
    assert list(simcity_night.standing(tonight, last, [own])), "a true rise on its own worlds"


def test_a_row_new_to_a_world_its_own_last_night_ran_clean_is_said_new() -> None:
    key = "book not the broker's, PARTIAL"
    clean = simcity_night.Past("2026-12-21T00:51", 20, "GREEN", {}, "range(0, 20)", None, {})
    new = {key: simcity_night.Finding(1, 3, {3: 1})}
    assert any(
        s.startswith(f"NEW: {key}") for s in simcity_night.alarms(new, 20, [clean], "range(0, 20)")
    )


def test_worlds_no_night_of_their_own_ran_are_set_beside_the_whole_board_of_an_older_night() -> (
    None
):
    key = "book not the broker's, PARTIAL"
    whole = simcity_night.Past("2026-12-19T22:38", 40, "RED", {key: 3}, "range(0, 40)", None)
    half = simcity_night.Past(
        "2026-12-21T00:51", 20, "RED", {key: 2}, "range(0, 20)", None, {key: {3: 2}}
    )
    now = {key: simcity_night.Finding(7, 3, {3: 2, 25: 5})}  # 7 against the whole 3
    said = simcity_night.alarms(now, 40, [whole, half], "range(0, 40)")
    assert any(s.startswith(f"DOUBLED: {key}") for s in said)


def test_a_rise_in_one_world_is_red_from_three_days_or_when_the_whole_night_doubled(
    tmp_path: Path,
) -> None:
    """O731, his 23 Dec: 1 day becoming 2 in one world of 20 held a halt. In one world a rise
    counts from three days; the whole night doubled, a kind of fault not seen the night before,
    and a broken promise are red at once, and an alarm of the old rule does not outlive it."""
    seeds, row = "range(80, 100)", simcity_night.Finding
    was = replace(
        _night("2026-12-23", 14, seeds, "GREEN"),
        rows={APART: 14, "other": 20},
        by_world={APART: {84: 1, 85: 6, 86: 7}, "other": {90: 20}},
    )

    def said(by: dict[int, int], **more: simcity_night.Finding) -> tuple[str, ...]:
        rows = {APART: row(sum(by.values()), 84, by), "other": row(20, 90, {90: 20})} | more
        return simcity_night.alarms(rows, 40, [was], seeds)

    assert said({84: 2, 85: 6, 86: 7}) == () == said({84: 3, 85: 6, 86: 7}), "one or two days more"
    assert said({84: 4, 85: 6, 86: 7}) == (f"DOUBLED: {APART} (was 1, now 4, world 84)",)
    assert said({85: 6, 86: 7, 87: 2}) == (), "a kind known the night before, in one world more"
    assert said({85: 6, 86: 7, 87: 3}) == (f"NEW: {APART} (3, world 87)",)
    assert said({84: 1, 85: 11, 86: 13}) == (), "each world under double, and so the night"
    spread = {84: 1, 85: 6, 86: 7} | {w: 1 for w in range(87, 100)} | {80: 1}
    assert said(spread) == (
        f"DOUBLED: {APART} (was 14, now 28, first world 84)",
    ), "the whole night"
    assert said({84: 1}, fresh=row(1, 92, {92: 1})) == ("NEW: fresh (1, first world 92)",)
    broken = replace(_made({}), broken=("a promise (in 1 worlds, the first world 84)",))
    assert not simcity_night.ended(tmp_path, NOW, [was], broken, seeds).green
    old = replace(was, verdict="RED", risen=(f"DOUBLED: {APART} (was 1, now 2, world 84)",))
    tonight = _made({APART: row(15, 84, {84: 2, 85: 6, 86: 7}), "other": row(20, 90, {90: 20})})
    assert simcity_night.ended(tmp_path, NOW, [old], tonight, seeds).green


def test_a_world_with_no_fault_tells_ten_counted_days_in_a_row_and_one_whose_days_failed_tells_none(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Root-blocker row 561: a world with no fault planted counts every day, and the night says
    one world of one held ten counted days in a row; the same night with every day failing, none,
    and one whose tenth day in a row failed, none."""
    #: no morning is done anything to
    monkeypatch.setattr(simcity, "eventful", lambda rng, *_: rng.randrange(10**9) < 0)
    monkeypatch.setattr(simcity_world, "FAULTY", 10**9)  #: no order meets a fault
    night = simcity.run(tmp_path, SHORT, ROOM, RATES, NOW, (0,))
    assert night.days >= 10 and all(held == frozenset(Clause) for held in night.weeks[0])
    assert "Worlds that held ten counted days in a row: 1 of 1." in night.words(), night.words()
    failed = replace(night, weeks={0: tuple(frozenset() for _ in night.weeks[0])})
    assert "Worlds that held ten counted days in a row: 0 of 1." in failed.words()
    nine = (frozenset(Clause),) * 9 + (frozenset(Clause) - {Clause.HALT},)
    assert "in a row: 0 of 1." in replace(night, weeks={0: nine * 2}).words()


def test_a_night_is_compared_only_with_nights_dealt_the_same_way_and_a_standing_alarm_outlives_a_new_dealing(  # noqa: E501 - the card names this test
    tmp_path: Path,
) -> None:
    """RB-765: counts are set beside nights of one dealing only; a standing alarm is never
    cleared by the dealing changing alone."""
    seeds = "range(40, 80)"
    rows = {APART: simcity_night.Finding(10, 72, {72: 10})}
    before = [simcity_night.Past("2026-12-24", 40, "GREEN", {APART: 4}, seeds, dealt="a")]
    assert simcity_night.alarms(rows, 40, before, seeds, dealt="a") == (
        f"DOUBLED: {APART} (was 4, now 10, first world 72)",
    )
    assert simcity_night.alarms(rows, 40, before, seeds, dealt="b") == ()
    rose = f"DOUBLED: {APART} (was 2, now 4, first world 72)"
    red = simcity_night.Past(
        "2026-12-24", 40, "RED", {APART: 4}, seeds, (APART,), {APART: {72: 4}}, (rose,), dealt="a"
    )
    night = _made({APART: simcity_night.Finding(4, 72, {72: 4})})
    made = simcity_night.ended(tmp_path, NOW, [red], night, seeds, dealt="b")
    assert made.alarms, "a standing alarm is not cleared by a new dealing alone"


def test_a_nights_dealing_mark_changes_when_its_tradable_lines_change() -> None:
    """Root-blocker row 769 (1): one more tradable line re-deals every world, so its mark is new."""
    worlds = range(40, 80)
    before = simcity_night.mark(worlds, ("AAPL", "NVDA", "VUSA"))
    assert simcity_night.mark(worlds, ("VUSA", "AAPL", "NVDA")) == before
    after = simcity_night.mark(worlds, ("AAPL", "NVDA", "VUSA", "MU"))
    assert after != before
    old = simcity_night.Past("2026-12-21", 40, "GREEN", {"prices fail": 3}, before)
    assert simcity_night.beside(40, [old], after) == []
    assert simcity_night.beside(40, [old], before) == [old]


def test_a_book_apart_the_session_after_its_fault_with_none_of_its_own_is_red_by_world_day_and_line() -> (  # noqa: E501
    None
):
    costs, nil = Charges(*(Decimal(0),) * 5), Decimal(0)
    days = [date(2025, 1, 6) + timedelta(days=n) for n in range(3)]

    def kept(on: date, apart: bool) -> Record:
        lines = ("VOD.L",) if apart else ()
        return Record(on, None if apart else Decimal(1), costs, nil, lines, nil, 0, (), 0)

    held = (kept(days[0], True), kept(days[1], True), kept(days[2], False))
    left_open = simcity.Account(3, held, ("DISCONNECT", "", ""))
    squared = simcity.Account(4, (kept(days[0], True), kept(days[1], False)), ("DISCONNECT", ""))
    broken, rows = simcity._broken([left_open, squared])
    assert rows["book not the broker's, DISCONNECT"].count == 2, rows
    said = [words for words in broken if days[1].isoformat() in words]
    assert said, broken
    assert all("world 3" in words and "VOD.L" in words for words in said), said
    assert not [words for words in broken if "world 4" in words], broken


def test_a_planted_fault_keeps_its_cause_until_the_desk_can_put_it_right_and_a_day_with_none_open_is_unplanted() -> (  # noqa: E501 - the card names this test
    None
):
    """Root-blocker row 871: a planted fault stays open till the desk can act on its line."""
    met, shut, opened = date(2020, 4, 9), date(2020, 4, 13), date(2020, 4, 14)
    for kind in ("a stray holding", "a lost stop", "a gap halt"):
        record = simcity_world.Planted(kind, "VOD.L", met)
        still, cause = simcity_world.carried((record,), shut, {"VOD.L"}, {"VOD.L"})
        assert cause == kind, (kind, cause)
        assert still == (record,), still
        closed, after = simcity_world.carried(still, opened, {"VOD.L"}, set())
        assert (closed, after) == ((), ""), (kind, closed, after)
        same_day, _ = simcity_world.carried((record,), met, {"VOD.L"}, set())
        assert same_day == (record,), "a record never closes on the day it is met"
    stray = simcity_world.Planted("a stray holding", "VOD.L", met)
    _, both = simcity_world.carried((stray,), shut, {"VOD.L", "AAPL"}, {"VOD.L", "AAPL"})
    assert both == "", "a second line apart with no record of its own leaves the day unexplained"
    none_open, unplanted = simcity_world.carried((), shut, {"VOD.L"}, {"VOD.L"})
    assert (none_open, unplanted) == ((), "")


def test_a_stray_left_over_a_shut_market_carries_yesterdays_cause_and_one_with_a_bar_or_unequal_shares_does_not() -> (  # noqa: E501 - the card names this test
    None
):
    """A stray kept over a shut market keeps its cause; a bar or shares moved end it."""
    stray, shut = (
        simcity_world.Planted("a stray holding", "ERNS", date(2020, 4, 9)),
        date(2020, 4, 13),
    )
    _, kept = simcity_world.carried((stray,), shut, {"ERNS"}, {"ERNS"})
    assert kept == "a stray holding"
    assert simcity_world.carried((stray,), shut, {"ERNS"}, set()) == ((), ""), "a bar today"
    even, uneven = {"ERNS": 21}, {"ERNS": 20}
    assert simcity_world.excused(kept, {"ERNS"}, even, even) == kept
    assert simcity_world.excused(kept, {"ERNS"}, even, uneven) == "", "shares moved"


def _bar(close: str) -> Bar:
    price = Decimal(close)
    return Bar(date(2026, 12, 23), price, price, price, price, 100)


def test_seeds_with_no_night_are_set_beside_their_own_baseline_on_the_same_bars_alone(
    tmp_path: Path,
) -> None:
    """`keep_baseline` writes the night, its commit, the files taken from a later day and a
    fingerprint of each line's bars; `judged_beside` gives the nights to be judged beside, the
    baseline among them only if every seed, dealing, line and bar is the same, and what it says
    (RB-899)."""

    seeds, dealt = simcity_night.mark(range(40), ("VUSA", "CSPX")), "one way"
    bars = {"VUSA": (_bar("90"),), "CSPX": (_bar("600"),)}
    others = [
        simcity_night.Past(
            "2026-12-25", 40, "GREEN", {"apart": 5},
            simcity_night.mark(range(40, 80), ("VUSA", "CSPX")), dealt=dealt,
        )
    ]  # fmt: skip
    lived = replace(others[0], at="2026-12-21", verdict="RED", rows={"apart": 16}, seeds=seeds)
    approved = simcity_night.APPROVED
    simcity_night.keep_baseline(tmp_path, lived, approved, ("desk/lines.py",), bars)

    def red(count: int, held: Mapping[str, tuple[Bar, ...]], asked: str = seeds, how: str = dealt,
            nights: list[simcity_night.Past] = others) -> tuple[tuple[str, ...], str]:  # fmt: skip
        rows = {"apart": simcity_night.Finding(count, 19)}
        beside, said = simcity_night.judged_beside(tmp_path, nights, asked, how, held)
        return simcity_night.alarms(rows, 40, beside, asked, how), " ".join(said)

    alone = simcity_night.alarms({"apart": simcity_night.Finding(16, 19)}, 40, others, seeds, dealt)
    assert alone[0].startswith("DOUBLED: apart (was 5, now 16"), "today's false alarm"
    alarms, said = red(16, bars)
    assert alarms == (), "a night like its baseline raises nothing"
    assert "f1611aa8e" in said and "desk/lines.py" in said, "it names its commit and later files"
    assert red(32, bars)[0] == ("DOUBLED: apart (was 16, now 32, first world 19)",)
    tonight = _made({"apart": simcity_night.Finding(16, 19)})
    made = simcity_night.ended(tmp_path, NOW, others, tonight, seeds, dealt, bars)
    assert made.green and "f1611aa8e" in made.words(), "the night ends green, saying its baseline"
    moved = {**bars, "CSPX": (_bar("600.01"),)}
    alarms, said = red(16, moved)
    assert alarms == alone, "one bar moved: judged as it is today"
    assert "CSPX" in said and "VUSA" not in said, "it says which line's bars moved"
    fewer = {"VUSA": bars["VUSA"]}
    assert red(16, fewer)[0] == alone, "a line gone: not used"
    assert red(16, bars, how="another way")[0] == (), "no night dealt so: none beside it, as today"
    other = simcity_night.mark(range(1, 41), ("VUSA", "CSPX"))
    assert red(16, bars, asked=other)[0] == alone, "one seed apart: not used"
    print_ = simcity_night.fingerprint(bars)
    own = [*others, replace(lived, at="2026-12-26", rows={"apart": 4}, bars=print_)]
    (rise,) = red(16, bars, nights=own)[0]
    assert rise.startswith("DOUBLED: apart (was 4, now 16"), "a night of its own comes first"


def test_a_baseline_kept_under_code_he_did_not_approve_is_set_aside_by_name(
    tmp_path: Path,
) -> None:
    """RB-943: only the desk he approved on 26 Dec may stand as SimCity's baseline."""
    bars = {"VUSA": (_bar("90"),)}
    seeds, dealt = simcity_night.mark(range(40, 80), bars), "one way"
    friday = simcity_night.Past("2026-12-25", 40, "RED", {"apart": 5}, seeds, dealt=dealt)
    lived = replace(friday, at="2026-12-21", verdict="GREEN", rows={"apart": 16})

    simcity_night.keep_baseline(tmp_path, lived, "0123abcd9", (), bars)
    beside, said = simcity_night.judged_beside(tmp_path, [friday], seeds, dealt, bars)
    assert lived not in beside, "a baseline of code he never approved is judged beside"
    assert any("set aside" in s and "0123abcd9" in s for s in said), said

    simcity_night.keep_baseline(tmp_path, lived, "f1611aa8e plus 77484cb1f", (), bars)
    beside, said = simcity_night.judged_beside(tmp_path, [friday], seeds, dealt, bars)
    assert beside[0] == lived, "the approved baseline is set beside the night, as today"
    assert any("f1611aa8e plus 77484cb1f" in s for s in said), said


def test_a_later_day_of_prices_deals_the_same_seed_the_same_world() -> None:
    """RB-921: a world shuffled the whole history, so one new day of prices dealt it again and no
    two nights a trading day apart were ever the same worlds."""
    line = next(x for x in LINES if x.venue == "US")
    days = venues.sessions(line.venue, date(2025, 1, 2), date(2026, 12, 24))
    kept = tuple(
        Bar(d, *(Decimal(100 + n % 7), Decimal(110), Decimal(90), Decimal(100 + n % 5)), 1)
        for n, d in enumerate(days)
    )
    later = Bar(date(2026, 12, 28), Decimal(101), Decimal(111), Decimal(91), Decimal(104), 1)
    for seed in (0, 62):
        now = simcity_night._market({line: kept}, random.Random(seed))  # noqa: S311
        after = simcity_night._market({line: (*kept, later)}, random.Random(seed))  # noqa: S311
        assert after == now, f"seed {seed} is another world after one more day"
        assert now[line][-1].day == date(2026, 12, 24)  # the whole kept history, none left out
    #: and a baseline kept before that day still stands on it (RB-899): its fingerprint is of the
    #: bars the worlds are dealt from, while a bar moved inside them is another fingerprint.
    prints = simcity_night._prints
    assert prints({"X": (*kept, later)}) == prints({"X": kept}), "a later day sets a baseline aside"
    assert prints({"X": (*kept[:-1], later)}) != prints({"X": kept}), "a bar gone goes unseen"


def test_a_night_of_the_same_seeds_on_other_prices_gives_way_to_their_baseline(
    tmp_path: Path,
) -> None:
    """Seeds 40 to 79 have a red night of 25 Dec, lived before SGLN's prices were mended: the same
    seeds, other worlds. It must not keep their approved baseline out, or Monday's night is red on
    13 counts of nothing. A night ended on the same bars comes first, as before."""

    bars = {"VUSA": (_bar("90"),), "SGLN": (_bar("70"),)}
    seeds, dealt = simcity_night.mark(range(40, 80), bars), "one way"
    friday = simcity_night.Past("2026-12-25", 40, "RED", {"apart": 5}, seeds, dealt=dealt)
    lived = replace(friday, at="2026-12-21", verdict="GREEN", rows={"apart": 16})
    simcity_night.keep_baseline(tmp_path, lived, "f1611aa8e plus 77484cb1f", (), bars)

    def judged(count: int, nights: list[simcity_night.Past]) -> tuple[tuple[str, ...], str]:
        rows = {"apart": simcity_night.Finding(count, 41)}
        beside, said = simcity_night.judged_beside(tmp_path, nights, seeds, dealt, bars)
        return simcity_night.alarms(rows, 40, beside, seeds, dealt), " ".join(said)

    alarms, said = judged(16, [friday])
    assert alarms == (), "beside its baseline, not beside Friday's other worlds"
    assert "2026-12-25" in said, "it says which night it left out"
    assert judged(32, [friday])[0] == ("DOUBLED: apart (was 16, now 32, first world 41)",)

    none, day = Decimal(0), datetime(2026, 12, 28, 23, tzinfo=UTC)
    made = simcity_night.Night(
        day, 40, 1, {}, 0, 0, 0, none, none, (), {}, (), (), {},
        {"apart": simcity_night.Finding(12, 41)},
    )  # fmt: skip
    simcity_night.ended(tmp_path, day, [friday], made, seeds, dealt, bars)
    kept = simcity_night.past(tmp_path)
    (rise,) = judged(24, kept)[0]
    assert rise.startswith("DOUBLED: apart (was 12, now 24"), "a night on the same bars comes first"


def test_seeds_with_a_baseline_of_their_own_carry_no_other_worlds_red_night(
    tmp_path: Path,
) -> None:
    """RB-1094: worlds 80-99's red night carried its alarms onto worlds 0-39 that have a baseline
    of their own; judged so, their baseline itself was red. A seed with a baseline is compared
    with it alone, and a real rise beside that baseline is still red."""
    bars = {"VUSA": (_bar("90"),)}
    seeds, far, dealt = "range(0, 40)", "range(80, 100)", "one way"
    base = simcity_night.Past("2026-12-21", 40, "GREEN", {"apart": 16}, seeds, dealt=dealt)
    simcity_night.keep_baseline(tmp_path, base, simcity_night.APPROVED, (), bars)
    alarm = "DOUBLED: apart (was 2, now 8, first world 84)"
    red = simcity_night.Past(
        "2026-12-27", 40, "RED", {"apart": 8}, far, dealt=dealt, risen=(alarm,)
    )
    same = _made({"apart": simcity_night.Finding(16, 19)})
    night = simcity_night.ended(tmp_path, NOW, [red], same, seeds, dealt, bars)
    assert night.alarms == () and night.green, "its own baseline alone: the same rows are green"
    worse = _made({"apart": simcity_night.Finding(32, 19)})
    rise = simcity_night.ended(tmp_path, NOW, [red], worse, seeds, dealt, bars)
    assert rise.alarms == ("DOUBLED: apart (was 16, now 32, first world 19)",)


def test_one_rule_judges_a_night_beside_its_own_and_the_file_is_shorter(tmp_path: Path) -> None:
    """One rule names the nights a night is judged beside (RB-952); the file is shorter."""
    own = simcity_night.Past("a", 2, "GREEN", {}, "range(0, 2)", dealt="d")
    other = replace(own, at="b", seeds="range(5, 7)")
    nights, _ = simcity_night.judged_beside(tmp_path, [other, own], "range(0, 2)", "d", {})
    assert nights[-1] == own and not hasattr(simcity_night, "with_baseline")
    assert Path(simcity_night.__file__).read_text("utf-8").count("\n") < 372
