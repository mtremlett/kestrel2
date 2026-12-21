"""simcitycmd: the command lives the saved store in a night, or in the next block of fresh seeds."""

from __future__ import annotations

import json
import sys
import threading
import time
from collections.abc import Sequence
from contextlib import suppress
from dataclasses import fields, replace
from datetime import UTC, date, datetime
from decimal import Decimal
from functools import partial
from pathlib import Path
from typing import Any, NoReturn
from unittest.mock import Mock

import pytest

from desk import command, keeper, simcity, simcitycmd, venues
from desk.broker import Crash, Fault, Pretend
from desk.lines import YARDSTICK, Line
from desk.orders import Order, Settings
from desk.simcity_checks import HALTS, RECORDED, SELLS_AT_OPEN
from desk.store import Bar

sys.path.insert(0, str(Path(__file__).parents[1] / "scenes"))  #: the scenes' rehearsal data
from rehearsal import CLEAN, SESSIONS  # noqa: E402  the path above comes first

SHORT = {line: [b for b in bars if b.day <= SESSIONS[50]] for line, bars in CLEAN.items()}
STORE = keeper.saved  #: the real store read, before the fixture stands in for it
RATES = {"GBP": Decimal(1), "USD": Decimal("0.79")}
NOW = datetime(2025, 11, 17, 22, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def saved(monkeypatch: pytest.MonkeyPatch) -> None:
    """The ten weeks of the rehearsal lines stand in for the desk's price store."""
    monkeypatch.setattr(simcitycmd, "TRADED", tuple(SHORT))
    monkeypatch.setattr(simcitycmd, "YARDSTICK", next(iter(SHORT)))
    monkeypatch.setattr(
        keeper,
        "saved",
        lambda _home, _day, lines: ({x: tuple(SHORT[x]) for x in lines}, frozenset()),
    )
    monkeypatch.setattr(
        command,
        "rates",
        lambda home, _day: RATES
        if home.name not in ("desk", "conformance")
        else pytest.fail(f"rates given a records folder, not the store's home: {home}"),
    )


def test_the_command_lives_the_saved_store_in_a_night_and_its_code_is_zero_only_for_green(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The weekday night is a fifth of the worlds and --full all of them; the night's words
    are the answer, and the record is kept under the desk's folder, red or green."""
    monkeypatch.setattr(simcitycmd, "QUICK", range(1))
    monkeypatch.setattr(simcity, "WORLDS", range(2))
    for argv, worlds in (([], 1), (["--full"], 2)):
        code = simcitycmd.main(argv, {"KESTREL2_DATA": str(tmp_path)}, lambda: NOW)
        printed = capsys.readouterr().out
        assert f"lived {worlds} seeded worlds" in printed
        deep = [x for x in (*simcitycmd.DEEP, "Lifecycle:") if x in printed]
        assert deep == ([] if not argv else [*simcitycmd.DEEP, "Lifecycle:"])
        assert code == int("SIMCITY RED" in printed or "BROKEN" in printed.split("Stress:")[-1])
    with (tmp_path / command.ROOT / simcity.NIGHTS).open(encoding="utf-8") as kept:
        assert len(kept.readlines()) == 3
    with pytest.raises(SystemExit):
        simcitycmd.main(["--fast"], {"KESTREL2_DATA": str(tmp_path)}, lambda: NOW)


def test_the_deep_line_names_stress_calibration_round_trip_and_breaks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A night's deep line missing any of the four names is refused; on a weekday the
    breaks are told as not due, never left out."""
    monkeypatch.setattr(simcity, "WORLDS", range(1))
    simcitycmd.main(["--full"], {"KESTREL2_DATA": str(tmp_path)}, lambda: NOW)
    lines = capsys.readouterr().out.splitlines()
    for name in simcitycmd.DEEP:
        assert sum(x.startswith(name) for x in lines) == 1, name
    assert simcitycmd.OFF_DAY in lines


def test_a_weekend_plants_a_break_in_each_gap_promise_and_the_deep_line_counts_each_caught(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """On a Saturday each of the three gap-night promises is planted wrong in turn in one world:
    the line says 3 planted, 3 caught. The night's own world, unplanted, breaks none of them."""
    monkeypatch.setattr(simcity, "WORLDS", range(1))
    market = {**SHORT, YARDSTICK: next(iter(SHORT.values()))}  #: the yardstick among its lines
    kept = {line: tuple(bars) for line, bars in market.items()}

    def held(
        home: Path, today: date, lines: Sequence[Line]
    ) -> tuple[dict[Line, tuple[Bar, ...]], frozenset[str]]:
        return STORE(home, today, lines) if home != tmp_path else (kept, frozenset[str]())

    monkeypatch.setattr(keeper, "saved", held)
    monkeypatch.setattr(simcitycmd, "TRADED", tuple(market))
    nights, live = list[simcity.Night](), simcity.run

    def recording(*a: Any, **k: Any) -> simcity.Night:
        nights.append(live(*a, **k))
        return nights[-1]

    monkeypatch.setattr(simcity, "run", recording)
    env = {"KESTREL2_DATA": str(tmp_path)}
    simcitycmd.main(["--full"], env, lambda: NOW.replace(day=22))
    told = [x for x in capsys.readouterr().out.splitlines() if x.startswith("Breaks:")]
    three = (SELLS_AT_OPEN, RECORDED, HALTS)
    assert told == [f"Breaks: 3 planted ({'; '.join(three)}), 3 caught."]
    assert not any(promise in broken for promise in three for broken in nights[0].broken)


def test_a_weekend_plants_one_break_in_the_gap_through_a_stop_promise_and_the_deep_line_counts_it_caught(  # noqa: E501 - the name is the promise
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A promise that stays kept under its plant is named BROKEN, which makes the deep night
    red."""
    saturday, room = NOW.replace(day=22), Settings(command.CAPITAL)
    green = simcity.Night(*[None] * len(fields(simcity.Night)))  # type: ignore[arg-type]
    monkeypatch.setattr(simcity, "run", lambda *_a, **_k: replace(green, broken=()))
    three = "; ".join((SELLS_AT_OPEN, RECORDED, HALTS))
    assert simcitycmd.breaks_told(SHORT, room, RATES, saturday).endswith(
        f"0 caught: BROKEN: turned nothing red: {three}."
    )


def test_a_soak_lives_the_next_unused_block_of_fresh_seeds_and_logs_each_block(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Blocks of two, for speed: the first soak starts at FIRST, the next after the highest."""
    monkeypatch.setattr(simcitycmd, "BLOCK", 2)
    for first in (100, 102):
        simcitycmd.main(["--soak"], {"KESTREL2_DATA": str(tmp_path)}, lambda: NOW)
        printed = capsys.readouterr().out
        assert "lived 2 seeded worlds" in printed and f"Soak: seeds {first}-{first + 1}." in printed
    logged = (tmp_path / simcitycmd.SOAKED).read_text(encoding="utf-8").splitlines()
    assert [json.loads(line)["first"] for line in logged] == [100, 102]


def test_the_worlds_are_built_from_the_keepers_store_and_not_the_old_desk_store(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A day only the keeper's daily store holds (desk/store is empty) reaches the worlds."""
    monkeypatch.undo()
    line, lived = Line("VUAG", "LSE", "GBP", 1), []

    def run(_root: Path, held: dict[Line, tuple[Bar, ...]], *_rest: object) -> simcity.Night:
        lived.append(held)
        raise RuntimeError("the worlds were given what the keeper holds")

    days = venues.sessions("LSE", date(2025, 8, 4), date(2025, 11, 17))
    prices = [Decimal(100 + n % 5) for n in range(len(days))]
    bars = tuple(
        Bar(d, p, p + 1, p - 1, p, 1000 + n)
        for n, (d, p) in enumerate(zip(days, prices, strict=True))
    )
    keeper.keep(tmp_path, NOW, (line,), lambda _line, _day: bars, lambda _l, _n: (), lambda: 0.0)
    monkeypatch.setattr(simcitycmd, "TRADED", (line,))
    monkeypatch.setattr(
        command,
        "rates",
        lambda home, _day: RATES
        if home.name not in ("desk", "conformance")
        else pytest.fail(f"rates given a records folder, not the store's home: {home}"),
    )
    monkeypatch.setattr(simcity, "run", run)
    with pytest.raises(RuntimeError, match="keeper holds"):
        simcitycmd.main([], {"KESTREL2_DATA": str(tmp_path)}, lambda: NOW)
    assert lived[0][line][-1].day == date(2025, 11, 14)


def test_a_planted_stuck_order_is_counted_in_the_lifecycle_by_where_it_ended() -> None:
    """Each order ends in one place: filled, part-filled, refused, or left working (stuck)."""
    line, on = next(iter(SHORT)), SESSIONS[1]
    price = SHORT[line][1].open
    for fault, ends in (
        (Fault.STRAND, "stuck"),
        (Fault.PARTIAL, "part"),
        (Fault.REJECT, "refused"),
        (None, "filled"),
    ):
        broker = Pretend(SHORT, {} if fault is None else {line.symbol: fault})
        broker.open(on)
        with suppress(Crash):
            broker.place(Order("A", line, 4, price, Decimal(1), price / 2))
        got = simcitycmd.lifecycle(broker)
        assert got == simcitycmd.Lifecycle(**{k: int(k == ends) for k in vars(got)})
    assert "1 filled" in got.words() and "0 stuck" in got.words()


def test_a_night_ends_inside_its_time_and_a_world_blocked_on_its_store_names_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The twenty worlds on the fixture end inside a stated time; a read of the price store
    that never returns ends the night with an error naming the phase and the waiting line."""
    began = time.monotonic()  # clock: ends a hang
    assert simcitycmd.main([], {"KESTREL2_DATA": str(tmp_path)}, lambda: NOW) in (0, 1)
    assert time.monotonic() - began < 300  # clock: ends a hang
    gate = threading.Event()
    monkeypatch.setattr(keeper, "saved", lambda *_: gate.wait())
    monkeypatch.setattr(simcitycmd, "LIMIT", 0.2)
    with pytest.raises(TimeoutError, match="(?s)stuck in reading the price store.*wait"):
        simcitycmd.main([], {"KESTREL2_DATA": str(tmp_path)}, lambda: NOW)
    gate.set()


def test_a_stuck_phase_names_every_threads_whole_stack() -> None:
    """A work waiting deep inside nested calls: the error names where it began and waits."""
    gate = threading.Event()

    def innermost_wait() -> None:
        gate.wait()

    def outermost_work() -> None:
        innermost_wait()

    with pytest.raises(TimeoutError) as stuck:
        simcitycmd.within(0.2, "nested", outermost_work)
    gate.set()
    words = str(stuck.value)
    assert "outermost_work" in words and "innermost_wait" in words and "MainThread" in words


def test_a_red_full_night_writes_red_on_the_deep_record_and_a_green_one_its_words(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Each deep night appends its words as exactly one dated line, `RED: ` first and code 1
    whichever part made it red (a broken promise, an order stuck working, the stress pass), and
    a night that dies keeps a red line naming why: the pre-flight reads the last line, and a
    red one is its NO-GO. A line break in the words never splits the record; a soak is a deep
    night too, and the weekday night keeps nothing there to lift a deep one's NO-GO."""
    lived, record = simcity.run, tmp_path / command.ROOT / simcitycmd.DEEP_RECORD
    env = {"KESTREL2_DATA": str(tmp_path)}
    monkeypatch.setattr(simcity, "WORLDS", range(1))
    kept, broke = "Stress: all kept.", "Stress: BROKEN: a planted day."
    nights = (((), kept, 0, 0), (("a\npromise",), kept, 0, 1), ((), kept, 1, 1), ((), broke, 0, 1))
    for turn, (broken, stressed, stuck, red) in enumerate(nights, 1):
        deep = (stressed, simcitycmd.Lifecycle(1, 0, 0, stuck))
        monkeypatch.setattr(
            simcity, "run", lambda *a, b=broken: replace(lived(*a[:6]), census={}, broken=b)
        )
        monkeypatch.setattr(simcitycmd, "stress", lambda *_, d=deep: d)
        code = simcitycmd.main(["--full"], env, lambda: NOW)
        said = " ".join(capsys.readouterr().out.split())
        lines = record.read_text("utf-8").splitlines()
        assert (code, lines[-1], len(lines)) == (red, "RED: " * red + said, turn), turn
        assert said.startswith("SIMCITY") and "2025-11-17 22:00 UTC" in lines[-1]
    monkeypatch.setattr(simcitycmd, "QUICK", range(1))
    monkeypatch.setattr(simcitycmd, "BLOCK", 1)
    for argv, kept_lines in (([], 4), (["--soak"], 5)):  #: the weekday night keeps none
        simcitycmd.main(argv, env, lambda: NOW)
        assert len(record.read_text("utf-8").splitlines()) == kept_lines, argv

    def dies(*_: object) -> NoReturn:
        raise RuntimeError("planted\nfault")

    died = "RED: SIMCITY DIED, 2025-11-17 22:00 UTC: RuntimeError: planted fault"
    for home, part, data in ((simcitycmd, "stress", tmp_path), (keeper, "saved", tmp_path / "new")):
        monkeypatch.setattr(home, part, dies)  #: the store's read: before the folder is made
        with pytest.raises(RuntimeError, match="planted"):
            simcitycmd.main(["--full"], {"KESTREL2_DATA": str(data)}, lambda: NOW)
    soaked, last = record.read_text("utf-8").splitlines()[4:]
    assert soaked.startswith("RED: SIMCITY") and "Soak: seeds 100-100." in soaked and last == died
    assert (tmp_path / "new" / command.ROOT / simcitycmd.DEEP_RECORD).read_text(
        "utf-8"
    ) == died + "\n"


def test_a_red_deep_run_ends_by_naming_what_turned_it_red(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The last line of a red deep run says what made it red, never only the orders' count."""
    lived, env = simcity.run, {"KESTREL2_DATA": str(tmp_path)}
    monkeypatch.setattr(simcity, "WORLDS", range(1))
    lost = "night 2025-11-16 ended with no verdict"
    for broken, alarms, stuck, cause in (
        ((), (lost,), 0, lost),
        (("a planted promise",), (), 0, "a planted promise"),
        ((), (), 1, "stuck"),
        ((), (), 0, ""),
    ):
        monkeypatch.setattr(
            simcity,
            "run",
            lambda *a, b=broken, c=alarms: replace(lived(*a[:6]), census={}, broken=b, alarms=c),
        )
        deep = ("Stress: all kept.", simcitycmd.Lifecycle(1, 0, 0, stuck))
        monkeypatch.setattr(simcitycmd, "stress", lambda *_, d=deep: d)
        code = simcitycmd.main(["--full"], env, lambda: NOW)
        last = capsys.readouterr().out.strip().splitlines()[-1]
        assert code == int(bool(cause))
        assert last.startswith("Red because:") == bool(cause) and cause in last, last


def test_a_deep_line_says_simulation_only_when_every_cause_is_a_night_that_spent_its_time(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """His 21 Dec: a night lost to its time limit, as its own line says, is the test's; a lost
    night with no such line, any other cause, and the two together are the order path's."""
    lived, env = simcity.run, {"KESTREL2_DATA": str(tmp_path)}
    record = tmp_path / command.ROOT / simcitycmd.DEEP_RECORD
    record.parent.mkdir()
    spent = "RED (SIMULATION): SIMCITY DIED, 2025-11-15 23:00 UTC: Overrun: no end\n"
    crash = "RED: SIMCITY DIED, 2025-11-16 23:00 UTC: KeyError: 'desk'\n"
    monkeypatch.setattr(simcity, "WORLDS", range(1))
    timed, crashed, silent = (
        simcitycmd.simcity_night.LOST.format(f"2025-11-{at}T23:00:09+00:00") for at in (15, 16, 14)
    )
    for alarms, broken, stuck, head in (
        ((timed,), (), 0, "RED (SIMULATION): SIMCITY RED"),
        ((crashed,), (), 0, "RED: SIMCITY RED"),
        ((silent,), (), 0, "RED: SIMCITY RED"),
        ((timed, "NEW: book not the broker's, CRASH (1, first world 14)"), (), 0, "RED: SIMCITY"),
        ((timed, "something no one has met before"), (), 0, "RED: SIMCITY RED"),
        ((timed,), ("a planted promise",), 0, "RED: SIMCITY RED"),
        ((timed,), (), 1, "RED: SIMCITY RED"),
        ((), (), 0, "SIMCITY GREEN"),
    ):
        record.write_text(spent + crash, encoding="utf-8")
        monkeypatch.setattr(
            simcity,
            "run",
            lambda *a, b=broken, c=alarms: replace(lived(*a[:6]), census={}, broken=b, alarms=c),
        )
        deep = ("Stress: all kept.", simcitycmd.Lifecycle(1, 0, 0, stuck))
        monkeypatch.setattr(simcitycmd, "stress", lambda *_, d=deep: d)
        assert simcitycmd.main(["--full"], env, lambda: NOW) == int(head != "SIMCITY GREEN")
        line = record.read_text("utf-8").splitlines()[-1]
        assert line.startswith(head) and all(cause in line for cause in alarms), line
        assert ("Red about the test itself" in line) == (timed in alarms)
    capsys.readouterr()


@pytest.mark.parametrize(
    ("died", "head"),
    [
        (simcitycmd.Overrun("no end in 1 s"), "RED (SIMULATION): SIMCITY DIED"),
        (TimeoutError("the desk's own"), "RED: SIMCITY DIED"),
        (KeyError("desk"), "RED: SIMCITY DIED"),
    ],
)
def test_a_deep_run_dead_on_its_time_limit_alone_is_the_tests_own(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, died: Exception, head: str
) -> None:
    monkeypatch.setattr(simcitycmd, "_lived", Mock(side_effect=died))
    with pytest.raises(type(died)):
        simcitycmd.main(["--full"], {"KESTREL2_DATA": str(tmp_path)}, lambda: NOW)
    record = tmp_path / command.ROOT / simcitycmd.DEEP_RECORD
    assert record.read_text("utf-8").startswith(head)
    with pytest.raises(simcitycmd.Overrun):
        simcitycmd.within(0.01, "a hang", lambda: threading.Event().wait(1))


def test_every_order_type_makes_its_round_trip_through_the_pretend_broker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A buy, a rested stop, a moved stop, a sale, a triggered stop and a cancel on a fresh
    pretend broker each end where sent; a broker whose stop is never cancelled is named and
    makes the deep night red, its words on the deep record."""
    trip = simcitycmd.round_trip(SHORT)
    assert trip.startswith("Round trip: 6 order types") and trip.endswith("each ended as sent.")
    monkeypatch.setattr(Pretend, "cancel_stop", lambda *_, **__: None)
    assert simcitycmd.round_trip(SHORT).endswith("BROKEN: a cancel ended otherwise.")
    lived, kept = simcity.run, ("Stress: all kept.", simcitycmd.Lifecycle(1, 0, 0, 0))
    monkeypatch.setattr(simcity, "WORLDS", range(1))
    monkeypatch.setattr(simcity, "run", lambda *a: replace(lived(*a[:6]), census={}, broken=()))
    monkeypatch.setattr(simcitycmd, "stress", lambda *_: kept)
    assert simcitycmd.main(["--full"], {"KESTREL2_DATA": str(tmp_path)}, lambda: NOW) == 1
    assert "BROKEN: a cancel" in capsys.readouterr().out


def test_a_soak_lives_a_thousand_fresh_worlds_ten_times_the_hundred_of_before_recut(
    tmp_path: Path,
) -> None:
    now = datetime(2025, 11, 17, 22, 0, tzinfo=UTC)
    first = simcitycmd.soak(tmp_path, now)
    assert (first.start, len(first)) == (100, 1000)
    second = simcitycmd.soak(tmp_path, now)
    assert second.start == first.stop and len(second) == 1000
    logged = (tmp_path / simcitycmd.SOAKED).read_text(encoding="utf-8").splitlines()
    assert [json.loads(line)["count"] for line in logged] == [1000, 1000]


def test_a_full_night_lives_one_block_of_the_worlds_and_three_nights_in_a_row_live_them_all(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    lived, record = simcity.run, tmp_path / command.ROOT / simcitycmd.DEEP_RECORD
    env = {"KESTREL2_DATA": str(tmp_path)}
    monkeypatch.setattr(simcity, "WORLDS", range(5))
    monkeypatch.setattr(simcitycmd, "FULL_BLOCK", 2)
    monkeypatch.setattr(
        simcitycmd, "stress", lambda *_: ("Stress: all kept.", simcitycmd.Lifecycle(1, 0, 0, 0))
    )
    asked: list[list[int]] = []

    def spy(*args: Any) -> Any:
        asked.append(list(args[5]))
        return lived(*args)

    monkeypatch.setattr(simcity, "run", spy)
    for day in (17, 18, 19, 20):
        simcitycmd.main(["--full"], env, partial(datetime, 2025, 11, day, 22, 0, tzinfo=UTC))
    capsys.readouterr()
    assert all(len(worlds) <= 2 for worlds in asked), f"worlds lived each night: {asked}"
    assert sorted(sum(asked[:3], [])) == [0, 1, 2, 3, 4], f"three nights: {asked}"
    assert asked[3] == asked[0], f"the fourth night starts the round again: {asked}"
    told = record.read_text("utf-8").splitlines()
    for worlds, line in zip(asked, told, strict=True):
        assert f"Full: seeds {worlds[0]}-{worlds[-1]} of 5." in line, line
