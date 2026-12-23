"""simcity: one command lives the desk's fourteen months in seeded worlds of them, at the pretend
broker with its faults, and writes one record; the census names every part of the money path
with the scenarios that ran it, and a part with none, or a promise of the desk's broken in any
world, turns the night red and names the world."""

from __future__ import annotations

import cProfile
import csv
import json
import random
import sys
import threading
from collections import Counter
from collections.abc import Callable
from contextlib import suppress
from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal
from itertools import pairwise
from pathlib import Path
from types import ModuleType
from typing import IO, Any
from unittest.mock import Mock

import pytest

from desk import (
    book,
    book_parts2,
    clearance,
    day,
    history_write,
    keeper,
    orders,
    paper,
    pnl,
    simcity,
    simcity_incidents,
    simcity_night,
    simcity_world,
    store_parts,
    strategy,
    supervisor,
    venues,
)
from desk.broker import RANDOM_FAULTS, Crash, Disconnected, Fault, Pretend, _Stop
from desk.incidents.gateway_silent import STOP_SILENT
from desk.incidents.one_line_orders import FAULTED, one_line_orders
from desk.incidents.one_line_stops import STOPS_FAULTED, one_line_stops
from desk.incidents.unbarred import UNBARRED
from desk.incidents.unheld import UNHELD
from desk.lines import NO_TAX, YARDSTICK, Line
from desk.orders import Settings
from desk.running_notes import RECOVERED, notes
from desk.running_parts import UNRESTED
from desk.simcity_census import Census, parts
from desk.store import Bar

sys.path.insert(0, str(Path(__file__).parents[1] / "scenes"))  #: the scenes' rehearsal data
from rehearsal import CLEAN, LINES, SESSIONS  # noqa: E402  the path above comes first

MARKET = {**CLEAN, YARDSTICK: CLEAN[LINES[1]]}  #: the yardstick among its lines, as the scenes'
ROOM, RATES = Settings(Decimal(10_000)), {"GBP": Decimal(1), "USD": Decimal("0.79")}
WIDE = replace(ROOM, open_risk=Decimal(1))  #: lines side by side: the cap is test_book's
NOW = datetime(2025, 11, 17, 22, 0, tzinfo=UTC)
#: Ten weeks of it: too few for every rule to buy and to sell.
SHORT = {line: [bar for bar in bars if bar.day <= SESSIONS[50]] for line, bars in MARKET.items()}
BRIEF = {x: [b for b in bars if b.day <= SESSIONS[30]] for x, bars in MARKET.items()}
WORLD = simcity_world._Counted  #: a world's broker, kept for a test that puts another in its place


def drawn(seed: int) -> random.Random:
    return random.Random(seed)  # noqa: S311 - a repeatable draw


def busy(
    patch: pytest.MonkeyPatch, root: Path, worlds: tuple[int, ...], market: simcity.Archive = SHORT
) -> simcity.Night:
    """The ten weeks, or the market given, in some worlds, with something done to the desk
    every morning it is fit for it and a fault waiting for every order."""
    patch.setattr(simcity, "EVENTFUL", 1)
    patch.setattr(simcity_world, "FAULTY", 1)
    return simcity.run(root, market, ROOM, RATES, NOW, worlds)


@pytest.fixture(scope="module")
def lived(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, simcity.Night, list[object]]:
    """One world of the fourteen months, lived once for every test here that reads it; with
    it, its life and its round trips, counted while its book still stood. It is a
    world that meets every scenario, before the send path cancelled what a dead desk left. And
    what each of its days read and wrote of the desk's own files, by file: each open counted as
    a read, each file swapped in (book_parts.keep) as a write, under "+" and the file's name."""
    root, live, seen = tmp_path_factory.mktemp("nights"), simcity._live, list[object]()
    run, swapped = simcity._Life.live, Path.replace
    was: Callable[..., IO[Any]] = Path.open
    reads = list[Counter[str]]()

    def watched(life: simcity._Life) -> None:
        live(life)
        seen.extend((life, life.trips, reads))

    def counted(life: simcity._Life, on: date) -> day.Record:
        reads.append(Counter())
        return run(life, on)

    def opened(path: Path, *args: Any, **kwargs: Any) -> IO[Any]:
        if reads:
            reads[-1][path.name] += 1
        return was(path, *args, **kwargs)

    def replaced(path: Path, target: str | Path) -> Path:
        if reads:
            reads[-1]["+" + Path(target).name] += 1
        return swapped(path, target)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(simcity, "_live", watched)
        patch.setattr(simcity._Life, "live", counted)
        patch.setattr(Path, "open", opened)
        patch.setattr(Path, "replace", replaced)
        return root, simcity.run(root, MARKET, ROOM, RATES, NOW, (7,)), seen


@pytest.fixture(scope="module")
def sound(tmp_path_factory: pytest.TempPathFactory) -> simcity.Night:
    """Two busy worlds of the desk as it stands, nothing in it broken by a test."""
    with pytest.MonkeyPatch.context() as patch:
        return busy(patch, tmp_path_factory.mktemp("sound"), (2, 3))


def test_a_world_of_the_fourteen_months_is_lived_with_every_fault_and_the_night_is_recorded(
    lived: tuple[Path, simcity.Night, list[object]],
) -> None:
    root, night, (life, trips, _) = lived
    assert isinstance(life, simcity._Life) and trips, "no round trip in fourteen months"
    plain = [record for record in life.records if record.profit is not None]
    counts = (len(life.records), len(life.records) - len(plain), trips, life.deaths)
    money = (sum(record.profit or 0 for record in plain), sum(r.market for r in plain))
    assert (night.days, night.withheld, night.trips, night.deaths) == counts, "a number misnamed"
    assert (night.profit, night.market) == money and len(set(counts + money)) == 6, "or the money"
    assert night.green and not (night.bare or night.broken), night.words()
    assert (night.worlds, night.days) == (1, len(SESSIONS) - 1), "a session without its day"
    assert all(night.met.values()), f"no order without a fault, or a fault never met: {night.met}"
    assert night.deaths == night.met[Fault.CRASH] + night.met[Fault.STRAND] >= 2
    assert night.withheld >= 2, "no day withheld for the hand's shares, or for the lost stop"
    assert set(night.idle) < set(strategy.STRATEGIES), "no rule ever held a line"
    verdict = "GREEN" if night.green else "RED"
    said = (f"SIMCITY {verdict}", "2025-11-17 22:00", "1 seeded worlds, 310 days", "0 with no")
    told = (f"again {night.deaths} times", f"On {night.withheld} days", f"made {night.market}.")
    made = f"{night.trips} round trips made {night.profit} pounds"
    for part in (*said, *told, made, *night.idle, *night.broken, *(f.value for f in RANDOM_FAULTS)):
        assert part in night.words(), f"the night did not say {part!r}: {night.words()}"
    with (root / simcity.NIGHTS).open(newline="", encoding="utf-8") as kept:
        header, row = csv.reader(kept)  #: one record for the night, each number under its name
    assert header == list(simcity.HEADER)
    assert dict(zip(header, row, strict=True)) == {
        **{"at": NOW.isoformat(), "verdict": verdict, "worlds": "1", "days": "310"},
        **{fault.name.lower(): str(night.met[fault]) for fault in RANDOM_FAULTS},
        **{"clean": str(night.met[None]), "deaths": str(night.deaths), "bare": ""},
        **{"withheld": str(night.withheld), "trips": str(night.trips)},
        **{"profit": str(night.profit), "market": str(night.market)},
        **{"idle": "; ".join(night.idle), "broken": "; ".join(night.broken)},
    }


def test_a_day_reads_the_desks_files_no_more_often_however_many_days_lie_behind_it(
    lived: tuple[Path, simcity.Night, list[object]],
) -> None:
    """THE DEEP RUN'S READS PER DAY ARE FLAT. Each simulated day read the rates whole some
    seventeen times and the records five, files that grow a row a day, so a day's work grew
    with the days behind it: 0.3 s at day 50 of a world of the saved lines, 1.3 s at day 1,700,
    and the 20 worlds never ended in the deep run's 7200 s (27 Nov: 01:03, 10:37, 12:40,
    14:41). Each of the desk's files is read once until it is written (book_parts.read_once),
    so a day reads each no more often than it writes it, and once more."""
    reads = lived[2][2]
    assert isinstance(reads, list) and len(reads) > 300, "fewer days than the fourteen months"
    for name in (book.RATES, day.RECORDS, book.LEDGER):
        often = [
            (n, r[name], r["+" + name]) for n, r in enumerate(reads) if r[name] > r["+" + name] + 1
        ]
        assert not often, f"{name}: (day, reads, writes) read twice for a write: {often[:5]}"
    written = {name: sum(r["+" + name] for r in reads) for name in (book.RATES, day.RECORDS)}
    assert min(written.values()) >= lived[1].days, f"not written each day: no count {written}"
    #: each is added to (book_parts.add), its reading grown by the day's rows: never read whole
    #: again (27 Nov), so in all the world's days it is read but once or twice
    assert all(sum(r[name] for r in reads) <= 2 for name in written), "read whole again by a day"


def _repeating(symbol: str, base: int) -> tuple[Line, tuple[Bar, ...]]:
    """A line whose every MONTH of sessions is the same rise and fall, so that a world, which deals
    the months again, is the same market however they are dealt: each day's work is the same."""
    line, bars = Line(symbol, "LSE", "GBP", 1, NO_TAX), list[Bar]()
    for t, on in enumerate(venues.sessions("LSE", date(2020, 1, 2), date(2021, 6, 30))[:330]):
        k = t % simcity.MONTH
        rise = k if k < simcity.MONTH // 2 else simcity.MONTH - k
        close = Decimal(base) * (100 + 3 * rise) / 100
        start = bars[-1].close if bars else close
        bars.append(Bar(on, start, max(start, close) + 1, min(start, close) - 1, close, 10_000))
    return line, tuple(bars)


def test_a_days_work_does_not_grow_with_the_days_the_desk_has_lived(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """THE DEEP RUN'S DAY IS FLAT (27 Nov): a world lives some 1,600 sessions, and a day that reads
    every bar, fill, record and rate behind it again grew from 220k calls at day 50 to 1.12M at day
    1,500, so twenty worlds never ended inside the deep run's 7200 s. In a market whose months are
    alike, once every rule's window is full (200 sessions), the calls of a day 80 sessions on are
    the calls of a day then, within a tenth: only the day's own work is done."""
    market = dict(_repeating(f"R{n}", 40 + 5 * n) for n in (1, 2))
    market[YARDSTICK] = next(iter(market.values()))
    calls, live = list[int](), simcity._Life.live

    def counted(life: simcity._Life, on: date) -> day.Record:
        made = [0]

        def profiled(_frame: object, event: str, _arg: object) -> None:
            made[0] += event in ("call", "c_call")

        sys.setprofile(profiled)
        try:
            return live(life, on)
        finally:
            sys.setprofile(None)
            calls.append(made[0])

    class Quiet(Census):  #: the census is a profiler too, and two cannot watch at once
        def now(self, scenario: str | None) -> None:
            self.scenario = scenario

    monkeypatch.setattr(simcity, "Census", Quiet)
    monkeypatch.setattr(simcity._Life, "live", counted)
    monkeypatch.setattr(simcity, "EVENTFUL", 10**9)  #: the same plain days, nothing done to them
    monkeypatch.setattr(simcity_world, "FAULTY", 10**9)
    room = Settings(Decimal(10_000), peak_fall=Decimal(1))  #: the 15% fall gate would idle the book
    night = simcity.run(tmp_path, market, room, {"GBP": Decimal(1)}, NOW, (7,))
    assert night.trips >= 20 and len(calls) >= 320, f"{night.trips} trips in {len(calls)} days"
    then, now = (sum(calls[at : at + 40]) / 40 for at in (200, 280))
    assert now <= then * 1.1, f"a day's calls grew from {then:.0f} to {now:.0f}"


def test_the_census_names_every_part_of_the_money_path_and_the_scenarios_that_ran_it(
    lived: tuple[Path, simcity.Night, list[object]],
) -> None:
    census = lived[1].census
    ran = {
        "strategy.decide": simcity.RULES,
        "day.run": simcity.DAY,
        "book.send": simcity.RESTART,
        "broker.Pretend.cancel": simcity.RESTART,  #: what a dead desk left working, cancelled
        "broker.Pretend.working": simcity.DAY,
        "broker.Pretend.inject": simcity.BEHIND,
        "broker.Pretend.cancel_stop": simcity.UNSTOPPED,
        "broker.Pretend.put_stop_back": simcity.UNSTOPPED,
        "broker.Pretend.restop": simcity.STOPS,
        "orders.gap_loss": simcity.STOPS,
        "orders.gapped": simcity.STOPS,
        "kill.pull": simcity.KILLED,
        "kill.main": simcity.KILLED,
        "kill.Killed.words": simcity.KILLED,
        "orders.Charges.total": simcity.DAY,  #: a property is a part as a method is
        "book_fills.round_trips": simcity.TRIPS,
        "book_fills.conformance_cost": simcity.TRIPS,
        "book_fills.told": simcity.TRIPS,
        "book_fills.attributed": simcity.TRIPS,
        "book.chains": simcity.TRIPS,
        "book_fills.currency_gain": simcity.TRIPS,
        **{f"broker.Fault.{fault.name}": simcity.FAULTS for fault in RANDOM_FAULTS},
    }
    for part, scenario in ran.items():
        assert scenario in census[part], f"{part} not run by {scenario!r}: {census.get(part)}"
    assert census["kill.pull"] == (simcity.KILLED,), "a part put down to a scenario not its own"
    #: every name a module of the path offers, and nothing kept to itself or only a wording
    assert {part for part in census if part.startswith("kill.")} == {
        *(
            f"kill.{name}"
            for name in ("pull", "main", "release", "drill", "drilled", "Killed.words")
        )
    }
    assert not [part for part in census if "._" in part or part.startswith("broker.Broker.")]


def test_a_worlds_market_is_the_saved_lines_on_their_own_days_dealt_again_by_its_number() -> None:
    numbered = {  #: each saved day's number where its volume was, to follow it into a world
        line: [replace(bar, volume=t) for t, bar in enumerate(bars)]
        for line, bars in MARKET.items()
    }
    none = {replace(LINES[0], symbol="NONE"): list[Bar]()}  #: a line with no bars saved
    backwards = dict(reversed((numbered | none).items()))  #: the lines saved in another order
    worlds = ((numbered | none, 1), (backwards, 1), (numbered, 2))
    one, same, other = (simcity._market(saved, drawn(seed)) for saved, seed in worlds)
    assert one.pop(*none) == same.pop(*none) == (), "bars made for a line that has none"
    assert one == same != other, "a world's number does not make its market, or makes them all"
    assert one[YARDSTICK] != one[LINES[1]], "two lines alike in the saved data move as one"
    for line, saved in numbered.items():
        made, dealt = one[line], [bar.volume for bar in one[line][1:]]
        assert [bar.day for bar in made] == [bar.day for bar in saved], "a day not the line's own"
        assert (made[0], made[-1].close) == (saved[0], saved[-1].close), "its first bar, its end"
        assert all(b.low <= min(b.open, b.close) <= max(b.open, b.close) <= b.high for b in made)
        assert all(b.open == a.close for a, b in pairwise(made)), "a gap the saved days had not"
        assert sorted(dealt) == list(range(1, len(saved))) != dealt, "a day lost, or none moved"
        together = sum(after - before == 1 for before, after in pairwise(dealt))
        assert together >= len(dealt) + -len(dealt) // simcity.MONTH, "a month's days parted"


def test_a_night_is_its_worlds_added_up_and_a_world_lived_alone_is_the_same_world_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seeds, live, run, shown = (3, 5, 8), simcity._live, day.run, list[object]()

    def watched(desk: Path, saved: simcity.Archive, *rest: Any) -> day.Record:
        shown.append(saved)
        return run(desk, saved, *rest)

    def lived_and_judged(life: simcity._Life) -> None:
        live(life)  #: on its last day the desk was shown its own world, whole
        assert shown[-1] == {line: list(bars) for line, bars in life.market.items()}
        life.promise("the test's own", life.seed == seeds[0])  #: broken in all but the first
        life.trips = life.seed  #: and round trips of the test's own, to be added up

    monkeypatch.setattr(day, "run", watched)
    monkeypatch.setattr(simcity, "_live", lived_and_judged)
    whole = busy(monkeypatch, tmp_path, seeds)
    alone = [busy(monkeypatch, tmp_path, (seed,)) for seed in seeds]
    assert len({night.profit for night in alone}) == len(seeds), "two worlds alike"
    for sum_of in ("worlds", "days", "deaths", "withheld", "trips", "profit", "market"):
        told = f"{sum_of}: a world lived alone is not the world it was in the night"
        assert getattr(whole, sum_of) == sum(getattr(night, sum_of) for night in alone), told
    assert whole.met == {fault: sum(night.met[fault] for night in alone) for fault in whole.met}
    assert sum(whole.met.values()) > whole.met[None] == 0, "an order met no fault"
    for part, ran in whole.census.items():
        assert set(ran) == {scenario for night in alone for scenario in night.census[part]}, part
    assert set(whole.idle) == set.intersection(*(set(night.idle) for night in alone))
    named = "the test's own (in 2 worlds, the first world 5)"
    assert named in whole.broken and named in whole.words(), whole.broken
    with (tmp_path / simcity.NIGHTS).open(newline="", encoding="utf-8") as kept:
        assert [row[1:3] for row in csv.reader(kept)][1:] == [["RED", "3"], *[["RED", "1"]] * 3]


def test_each_thing_done_to_the_desk_has_its_turn_and_one_never_done_leaves_its_parts_bare(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(simcity, "EVENTFUL", 10**9)  #: nothing is done to any desk
    night = simcity.run(tmp_path, SHORT, ROOM, RATES, NOW, range(2))
    assert not night.green and "SIMCITY RED" in night.words()
    assert {f"never happened: {scenario}" for scenario, _ in simcity.EVENTS} <= {*night.broken}
    assert any("every rule asks" in broken for broken in night.broken), "ten weeks is too few"
    assert {"kill.pull", "kill.drill", "book.turn"} <= {*night.bare}, "a part not run, not named"
    assert all(part in night.words() for part in night.bare + night.broken)
    assert "day.run" not in night.bare, "a part that ran was called bare"

    #: the kill switch alone, every morning a desk is fit for it
    monkeypatch.setattr(simcity, "EVENTS", simcity.EVENTS[2:5])
    again = busy(monkeypatch, tmp_path, (0,))
    assert again.census["kill.pull"] == (simcity.KILLED,) and "kill.drill" not in again.bare
    assert not [broken for broken in again.broken if "never happened" in broken], again.broken
    assert "broker.Pretend.inject" in again.bare, "bare follows the scenario that did not run"

    #: three things that leave the desk fit: dealt in threes, each once, in the seed's order
    done: list[str] = []

    def thing(name: str) -> simcity.Event:
        return name, lambda life, on: done.append((name, life.live(on))[0])  #: a plain day

    monkeypatch.setattr(simcity, "EVENTS", tuple(map(thing, "abc")))
    busy(monkeypatch, tmp_path, (1,))
    deals = {"".join(done[at : at + 3]) for at in range(0, len(done) - 2, 3)}
    assert len(deals) > 1 and all(sorted(deal) == [*"abc"] for deal in deals), done


def test_a_desk_that_stops_is_a_red_night_and_a_night_that_dies_is_an_error_and_is_not_kept(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.raises(ValueError, match="UTC"):
        simcity.run(tmp_path, SHORT, ROOM, RATES, NOW.replace(tzinfo=None))
    #: the yardstick is not in the data: in each of a night's hundred worlds the desk stops
    night = simcity.run(tmp_path, {line: SHORT[line] for line in LINES}, ROOM, RATES, NOW)
    stopped = "the desk stops on no day (in 100 worlds, the first world 0 on day 1, saying: "
    assert [b for b in night.broken if b.startswith(stopped) and "no close of" in b], night.broken
    assert (night.worlds, night.days, night.trips) == (100, 0, 0) and stopped in night.words()
    (tmp_path / simcity.NIGHTS).unlink()

    def fall(*_: object) -> None:
        raise RuntimeError("not the desk's word: the floor gave way")

    monkeypatch.setattr(day, "run", fall)
    with pytest.raises(RuntimeError, match="the floor") as died:
        simcity.run(tmp_path, SHORT, ROOM, RATES, NOW, (4, 7))
    assert "world 4" in died.value.__notes__[0], "the world it died in is not named"
    assert sys.getprofile() is None, "the census went on watching after the night died"
    probe = cProfile.Profile()  #: and where a profiler left on refuses a second, none does
    probe.enable()
    probe.disable()
    assert sorted(p.name for p in tmp_path.iterdir()) == ["simcity_findings.json", "worlds"]
    *_, unended = simcity_night.past(tmp_path)
    assert unended.verdict is None, "a night that died was kept with a verdict"
    assert (tmp_path / "worlds" / "4").is_dir(), "a world's folder is root/worlds/<seed>"
    (tmp_path / "worlds" / "4" / "old").write_text("last night", encoding="utf-8")
    probe_seen = list[bool]()
    monkeypatch.setattr(
        simcity, "_live", lambda life: probe_seen.append(not (life.desk / "old").exists())
    )
    simcity.run(tmp_path, SHORT, ROOM, RATES, NOW, (4,))
    assert probe_seen == [True], "last night's leftover was still there as the world began"
    (tmp_path / simcity.NIGHTS).unlink()
    (tmp_path / simcity.NIGHTS).write_text("something else\n", encoding="utf-8")
    monkeypatch.setattr(simcity, "_live", None)  #: refused before the night is lived at all
    with pytest.raises(ValueError, match="not SimCity's nights"):
        simcity.run(tmp_path, SHORT, ROOM, RATES, NOW)


def test_a_worlds_broker_draws_faults_at_its_door_and_counts_each_when_it_is_used_up(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    door = simcity_world._Counted(SHORT, drawn(0))
    order = orders.Order("o-1", LINES[0], 1, Decimal(50), Decimal(1), Decimal(45))
    monkeypatch.setattr(simcity_world, "FAULTY", 1)  #: a fault waits for every order
    door.place(order)  #: no market has opened yet: the fault still waits on its line
    door.open(SESSIONS[1])
    for n in (2, 3):
        with suppress(Crash, Disconnected):
            door.place(replace(order, order_id=f"o-{n}"))
    assert (door.met[None], sum(door.met.values()), door.buys) == (1, 3, 3), door.met
    monkeypatch.setattr(simcity_world, "FAULTY", 10**9)  #: and for none
    assert door.place(replace(order, order_id="o-4")).reason is None and door.met[None] == 2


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


def test_a_worlds_morning_after_a_day_apart_is_given_to_the_desks_recovery_and_no_other(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    life = simcity._Life(tmp_path, SHORT, ROOM, RATES, 0, Census(simcity.PATH))
    asked, lived = list[date](), life.live
    apart = SESSIONS[3]

    def live(on: date) -> object:
        record = lived(on)
        if on == apart:
            record = life.records[-1] = replace(record, mismatches=("XXX",), profit=None)
        return record

    monkeypatch.setattr(life, "live", live)
    monkeypatch.setattr(simcity_world, "put_right", lambda _, on: asked.append(on))
    simcity._live(life)
    assert asked == [after.day for r, after in pairwise(life.records) if r.mismatches]
    assert apart in {r.day for r in life.records if r.mismatches}


def test_a_gap_night_drawn_on_a_holiday_of_its_stopped_lines_still_keeps_the_days_record(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """World 1, 8 Dec: the gap drawn on VE Day, stops resting on London lines alone, lived no
    day, so the next session found no record for it and the desk stopped (pattern 20)."""
    monkeypatch.setattr(simcity_world, "FAULTY", 10**9)
    life, seen = simcity._Life(tmp_path, MARKET, ROOM, RATES, 0, Census(simcity.PATH)), list[date]()
    shut = SESSIONS[82]  #: Boxing Day: the US trades, London is shut
    assert shut not in {bar.day for bar in MARKET[LINES[0]]}, "not a London holiday"
    life.pretend.open(SESSIONS[81])
    life.pretend.place(orders.Order("o-1", LINES[0], 4, Decimal(50), Decimal(1), Decimal(1)))
    assert life.pretend.resting_stops(), "no London stop resting"
    monkeypatch.setattr(life, "live", seen.append)
    assert simcity._through(life, shut) is False, "a gap opened under no trading stop"
    assert seen == [shut], "the day the gap could not open was not lived: no record for it"


def test_a_part_behind_a_wrapper_is_still_a_part() -> None:
    class Offered:
        @classmethod
        def made(cls) -> None: ...

        @staticmethod
        def plain() -> None: ...

        def _kept(self) -> None: ...

    fake = ModuleType("desk.fake")
    Offered.__module__, fake.Offered = fake.__name__, Offered  # type: ignore[attr-defined]
    assert sorted(name.rpartition("Offered.")[2] for name in parts((fake,)).values()) == [
        *("made", "plain")
    ], "a classmethod or a staticmethod passed over, or a private name counted"


@pytest.mark.parametrize(
    ("owner", "name", "broken_desk", "promises", "first"),
    [  #: the shares never appear; the broker forgets its orders; the record differs alone; it
        #: never differs; no fill is kept; what a dead desk left working is never cancelled;
        #: each day's profit a penny out; his limit two lines
        #: fewer; the broker fills at the saved prices, not the world's; and, with the switch
        #: the one thing done to the desk, it stops nothing
        (Pretend, "inject", lambda *_: None, ["a position the desk did not make"], 0),
        (Pretend, "report", lambda *_: None, ["reached the broker twice"], 0),
        (
            book,
            "reckon",
            lambda *_: ({}, ("L01",), set(), ()),
            ["nothing is bought", "no line is"],
            0,
        ),
        (book, "reckon", lambda *_: ({}, (), set(), ()), ["with no stop at the broker"], 0),
        (book, "collect", lambda *_, **__: None, ["the ledger is the broker's own fills"], 0),
        (book, "_settle", lambda *_: None, ["left working"], 0),
        (day, "_bare", lambda *_: None, ["on that day's list"], 2),
        (day, "pennies", lambda p: orders.pennies(p) + Decimal("0.01"), ["profits add up"], 0),
        (simcity_world, "HOLDINGS", 3, ["never more than 3 lines are held"], 0),
        (
            simcity_world,
            "_Counted",
            lambda _, rng: WORLD(SHORT, rng),
            ["inside its day's range"],
            0,
        ),
        (book, "_unless_killed", lambda *_: None, ["nothing reaches the", "drill is on the"], 4),
    ],
)
def test_a_promise_the_desk_breaks_in_any_world_turns_the_night_red_and_names_the_world(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    sound: simcity.Night,
    owner: object,
    name: str,
    broken_desk: object,
    promises: list[str],
    first: int,
) -> None:
    monkeypatch.setattr(owner, name, broken_desk)
    names = [scenario for scenario, _ in simcity.EVENTS]  #: up to the unheld line, by name
    monkeypatch.setattr(simcity, "EVENTS", simcity.EVENTS[first : names.index(UNHELD) + 1])
    night = busy(monkeypatch, tmp_path, (0, 1))
    for promise in promises:
        assert promise not in str(sound.broken), "broken on a sound desk"
        assert [b for b in night.broken if promise in b and "the first world" in b], night.broken
    assert not night.green and f"BROKEN: {'; '.join(night.broken)}." in night.words()


def test_a_world_whose_stop_sells_a_share_no_side_holds_breaks_the_never_short_promise(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, sound: simcity.Night
) -> None:
    """8 Dec: a one-share buy's stop sold twice (MSTR, NVDA): a stop for more than is held."""

    named = list[str]()

    def twice(life: simcity._Life, on: date) -> None:
        symbol = sorted({x.symbol for x in life.begun(on)} - set(book.positions(life.desk)))[0]
        life.pretend.inject(symbol, 1)
        rule = next(iter(strategy.STRATEGIES))  #: its stop guards two shares, one is held
        life.pretend._stops[symbol] = _Stop(f"20250101-{rule}-{symbol}-stop", 2, Decimal(10**6))
        named.append(symbol)
        life.live(on)

    assert "short" not in str(sound.broken), "broken on a sound desk"
    monkeypatch.setattr(simcity, "EVENTS", (("a second stop", twice),))
    night = busy(monkeypatch, tmp_path, (2, 3))
    assert [b for b in night.broken if "never holds a line short" in b], night.broken
    assert f"the broker held {named[0]} short" in str(night.broken), "the line is named"


def test_a_line_not_yet_begun_is_left_out_and_named_while_every_day_is_lived(
    tmp_path: Path,
) -> None:
    late = LINES[0]
    young = {**SHORT, late: [bar for bar in SHORT[late] if bar.day >= SESSIONS[30]]}
    night = simcity.run(tmp_path, young, ROOM, RATES, NOW, (3,))
    assert late.symbol in night.left and late.symbol in night.words()
    assert not [b for b in night.broken if b.startswith("the desk stops")], night.broken
    assert night.days == len(SESSIONS[1:51])


def test_scenarios_choose_only_lines_that_have_begun_so_a_late_line_halts_and_faults_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    both = {name: (name, fn) for name, fn in simcity.EVENTS}
    chosen = (
        both[simcity.GAPPED],
        both[UNBARRED],
        both[STOP_SILENT],
    )
    monkeypatch.setattr(simcity, "EVENTS", chosen)
    monkeypatch.setattr(simcity, "EVENTFUL", 1)
    late = LINES[0]  #: the first London line by name, which the scenarios once always chose
    young = {**SHORT, late: [bar for bar in SHORT[late] if bar.day >= SESSIONS[49]]}
    night = simcity.run(tmp_path, young, ROOM, RATES, NOW, (3,))
    assert late.symbol in night.left
    assert not [b for b in night.broken if "FAULT" in b or "stops on" in b], night.broken


def test_the_nights_events_include_the_one_line_orders_incident() -> None:
    assert (FAULTED, one_line_orders) in {*simcity.EVENTS}


def test_the_nights_events_include_the_one_line_stops_incident() -> None:
    assert (STOPS_FAULTED, one_line_stops) in {*simcity.EVENTS}


def test_the_nights_events_live_the_four_data_faults(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    named = tuple(words for words, _ in simcity_incidents.DATA_EVENTS)
    assert named == simcity_incidents.DATA_FAULTS
    assert all(e in simcity.EVENTS for e in simcity_incidents.DATA_EVENTS)
    monkeypatch.setattr(simcity, "EVENTS", simcity_incidents.DATA_EVENTS)
    monkeypatch.setattr(simcity, "EVENTFUL", 1)
    result = simcity.run(tmp_path / "named", SHORT, ROOM, RATES, NOW, (1, 2, 3))
    for words in simcity_incidents.DATA_FAULTS:
        assert words not in str(result.broken), "GREEN: each fault is named by the desk"
        assert words in result.census["day.run"], f"the census names: {words}"
    monkeypatch.setattr(history_write, "recent", lambda now: now)
    monkeypatch.setattr(store_parts, "_far", lambda *_: False)
    monkeypatch.setattr(history_write, "clashes", lambda *_: [])
    monkeypatch.setattr(pnl, "_base", lambda _s, c, _b, _f, since: (c, since))
    result = simcity.run(tmp_path / "red", SHORT, ROOM, RATES, NOW, (1, 2, 3))
    for words in simcity_incidents.DATA_FAULTS:
        assert any(words in broken for broken in result.broken), f"RED without: {words}"


def test_a_buy_waiting_under_a_stop_sized_for_it_passes_the_preflight_and_without_that_is_red(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """7 Dec, preflight NOT READY: VHYG's stop for 25, the book 24, a buy of 1 waiting (#3472)."""
    event = ((simcity_incidents.SIZED_STOP, simcity_incidents.sized_stop),)
    monkeypatch.setattr(simcity, "MORNINGS", event)
    monkeypatch.setattr(simcity, "EVENTFUL", 10**9)
    result = simcity.run(tmp_path / "read", SHORT, ROOM, RATES, NOW, (1, 2, 3))
    assert simcity_incidents.SIZED_STOP not in str(result.broken)
    assert simcity_incidents.SIZED_STOP in result.census["day.run"]
    monkeypatch.setattr(clearance, "_waiting", lambda *_: {})  #: the waiting buy weighed by no rule
    result = simcity.run(tmp_path / "without", SHORT, ROOM, RATES, NOW, (1, 2, 3))
    assert any(simcity_incidents.SIZED_STOP in broken for broken in result.broken)


@pytest.mark.parametrize("fault", [Fault.CRASH, Fault.STRAND])
def test_a_desk_dying_after_the_broker_has_its_order_restarts_with_the_brokers_book(
    tmp_path: Path, fault: Fault
) -> None:
    symbol = "L04"  #: the clean world's first buy, on its 21st session
    broker = Pretend(MARKET, {symbol: fault})
    deaths, records = 0, list[day.Record]()
    for on in SESSIONS[1:40]:
        broker.open(on)
        saved = {x: list(bars[: store_parts.upto(bars, on)]) for x, bars in MARKET.items()}
        while True:  #: the desk died mid-send: it is started again, and runs the same day
            try:
                records.append(day.run(tmp_path, saved, broker, ROOM, on, RATES, True))
                break
            except Crash:
                deaths += 1
        if deaths and dict(broker.holdings()).get(symbol):
            break
    mine = {s: n for s, n in broker.holdings() if s == symbol}
    held = {s: n for s, n in book.positions(tmp_path).items() if s == symbol}
    assert deaths == 1 and mine, "the desk never died with the broker holding its buy"
    assert not records[-1].mismatches, records[-1].mismatches
    assert held == mine, "the book is not the broker's"
    assert symbol in dict(broker.stops()), "a share left without a stop"
    assert len(broker.submitted()) == len(set(broker.submitted())), "a share bought twice"


def test_more_worlds_keep_each_failing_seed_and_never_touch_the_readiness_record(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, sound: simcity.Night
) -> None:
    """A planted broken promise in one seed is kept with its seed, promise and commit; a second
    run draws new seeds; the deep record the pre-flight reads is byte for byte unchanged."""
    from desk import command, simcitycmd

    monkeypatch.setattr(simcitycmd, "BLOCK", 2)
    monkeypatch.setattr(simcitycmd, "TRADED", tuple(SHORT))
    monkeypatch.setattr(simcitycmd, "YARDSTICK", next(iter(SHORT)))
    monkeypatch.setattr(
        keeper,
        "saved",
        lambda _h, _d, lines: ({x: SHORT[x] for x in lines}, frozenset()),
    )
    monkeypatch.setattr(command, "rates", lambda *_: RATES)
    monkeypatch.setattr(
        simcity,
        "run",
        lambda _root, _a, _r, _ra, _at, worlds, **_k: replace(
            sound, broken=("a planted promise",) * (worlds[0] == 101)
        ),
    )
    env = {"KESTREL2_DATA": str(tmp_path)}
    record = tmp_path / command.ROOT / simcitycmd.DEEP_RECORD
    record.parent.mkdir(parents=True)
    record.write_bytes(b"the last deep line\n")
    for _ in range(2):
        simcitycmd.main(["--more"], env, lambda: NOW)
    kept = [json.loads(x) for x in (tmp_path / simcitycmd.FAILING).read_text("utf-8").splitlines()]
    assert [(k["seed"], k["promises"]) for k in kept] == [(101, ["a planted promise"])]
    assert kept[0]["commit"]
    logged = (tmp_path / simcitycmd.SOAKED).read_text("utf-8").splitlines()
    firsts = [json.loads(x)["first"] for x in logged]
    assert firsts == [100, 102]
    assert record.read_bytes() == b"the last deep line\n"


def test_a_seed_that_dies_or_hangs_is_kept_as_failing_and_the_block_goes_on(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, sound: simcity.Night
) -> None:
    from desk import command, simcitycmd

    monkeypatch.setattr(simcitycmd, "BLOCK", 3)
    monkeypatch.setattr(simcitycmd, "PER_WORLD", 0.3)
    monkeypatch.setattr(simcitycmd, "TRADED", tuple(SHORT))
    monkeypatch.setattr(simcitycmd, "YARDSTICK", next(iter(SHORT)))
    monkeypatch.setattr(
        keeper,
        "saved",
        lambda _h, _d, lines: ({x: SHORT[x] for x in lines}, frozenset()),
    )
    monkeypatch.setattr(command, "rates", lambda *_: RATES)

    def lives(
        _root: Path, _a: object, _r: object, _ra: object, _at: object, worlds: list[int]
    ) -> object:
        if worlds[0] == 100:
            raise TypeError("planted death")
        if worlds[0] == 101:
            threading.Event().wait(5)
        return sound

    monkeypatch.setattr(simcity, "run", lives)
    assert simcitycmd.main(["--more"], {"KESTREL2_DATA": str(tmp_path)}, lambda: NOW) == 1
    kept = [json.loads(x) for x in (tmp_path / simcitycmd.FAILING).read_text("utf-8").splitlines()]
    assert [k["seed"] for k in kept] == [100, 101]
    assert "planted death" in kept[0]["promises"][0] and "stuck" in kept[1]["promises"][0]


def test_more_refuses_before_drawing_a_block_when_the_commit_cannot_be_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import subprocess

    from desk import simcitycmd

    refused = subprocess.CompletedProcess(["git"], 128, stdout="", stderr="no repo")
    monkeypatch.setattr(supervisor, "git", lambda *_a, **_k: refused)
    with pytest.raises(ValueError, match="commit"):
        simcitycmd.more(tmp_path, SHORT, ROOM, RATES, NOW)
    assert not (tmp_path / simcitycmd.SOAKED).exists()


def test_a_line_halted_for_an_hour_gets_no_order_fill_or_stop_move_until_it_trades_again() -> None:
    """FIA 2.3: a halted line fills no order, tests no stop and has none moved on a price it
    lacks; the orders it was sent rest, and its stop and orders act again when it resumes."""
    door, line = Pretend(MARKET, {}), LINES[0]
    day_a, day_b = SESSIONS[80], SESSIONS[81]
    door.open(day_a)
    door.place(orders.Order("o-1", line, 4, Decimal(10**6), Decimal(1), Decimal(1)))
    held = door.fills()
    assert len(held) == 1 and door.resting_stops(), "the buy filled with its stop resting"
    door.halt(line.symbol)
    door._stops[line.symbol] = replace(door._stops[line.symbol], level=Decimal(10**6))
    door.open(day_b)
    report = door.place(orders.Order("o-2", line, 4, Decimal(10**6), Decimal(1), Decimal(1)))
    with pytest.raises(ValueError, match="halted"):
        door.restop(line.symbol, Decimal(10**5))
    assert report.fills == () and door.working() == ("o-2",), "the order rests unfilled"
    assert door.fills() == held and door.resting_stops()[line.symbol][1] == Decimal(10**6)
    door.resume(line.symbol)
    assert not door.working(), "acting again: the resting order filled"
    assert [f.order_id for f in door.fills()][1:] == ["o-1-stop", "o-2"], "stops first, as at open"


def test_a_day_twice_the_busiest_ends_every_round_in_its_time_and_drops_no_order(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """RTS 6 art. 10 STRESS (his 17 Dec): twice the busiest day's lines. Each day's orders, each
    waiting its fill and close, end inside the step's time, and every order sent is kept."""
    twin = {replace(line, symbol=f"{line.symbol}X"): bars for line, bars in MARKET.items()}
    twin.pop(replace(YARDSTICK, symbol=f"{YARDSTICK.symbol}X"), None)
    sent, live = list[int](), simcity._Life.live

    def counted(life: simcity._Life, on: date) -> day.Record:
        before = len(life.pretend.submitted())
        record = live(life, on)
        sent.append(len(life.pretend.submitted()) - before)
        return record

    monkeypatch.setattr(simcity._Life, "live", counted)
    monkeypatch.setattr(simcity, "EVENTFUL", 10**9)
    monkeypatch.setattr(simcity_world, "FAULTY", 10**9)
    night = simcity.run(tmp_path, {**MARKET, **twin}, ROOM, RATES, NOW, (7,))
    kept = [b for b in night.broken if not b.startswith("never happened")]  #: no event is drawn
    assert not kept and not night.withheld, f"a promise broken: {kept}"
    assert max(sent) > 0 and sum(sent) >= night.trips, f"{sum(sent)} orders for {night.trips}"
    assert max(sent) <= paper.MAX_ORDERS, f"a day sent {max(sent)}, past {paper.MAX_ORDERS}"
    worst = max(sent) * (paper.FILL_SECONDS + paper.CLOSE_SECONDS) + paper.OTHER_SECONDS
    assert worst + paper.STEP_MARGIN <= paper.STEP_SECONDS, f"a round of {worst} s"
