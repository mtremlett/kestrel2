"""simcity_night: a desk's mornings in SimCity, its stranger drill beside the lines it holds."""

from __future__ import annotations

import pickle
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass, fields, replace
from datetime import UTC, date, datetime, time
from decimal import Decimal, localcontext
from pathlib import Path
from random import Random
from types import SimpleNamespace
from typing import Any, cast

import pytest
from test_simcity import NOW, RATES, ROOM, SHORT

from desk import (
    book,
    command,
    day_money,
    intraday,
    kill,
    orders,
    simcity,
    simcity_night,
    simcity_world,
    strategy,
)
from desk.broker import RANDOM_FAULTS, Fill, Pretend, Report
from desk.day_parts import Clause, Record
from desk.halt import Stopped
from desk.lines import YARDSTICK
from desk.orders import Charges, Order, Sale, Settings
from desk.simcity_census import Census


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
    monkeypatch.setattr(simcity, "EVENTFUL", 10**9)  #: a clean week: nothing done to the desk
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
    (said,) = simcity_night.alarms(same, 20, [*last, _past({}, None)])
    assert "ended with no verdict" in said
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
    night that died, stay beside the last night of as many, and a dead night is still red."""
    rows = {APART: simcity_night.Finding(16, 19)}
    others = [_night("2026-12-18", 16, ""), _night("2026-12-19", 5, "40-79")]
    assert simcity_night.alarms(rows, 40, others, "0-39") == simcity_night.alarms(rows, 40, others)
    assert simcity_night.alarms(rows, 40, others, "0-39")[0].startswith("DOUBLED")
    dead = [*others, _night("2026-12-20", 0, "0-39", None)]
    lost, rise = simcity_night.alarms(rows, 40, dead, "0-39")
    assert "ended with no verdict" in lost and rise.startswith("DOUBLED")


def test_a_night_kept_before_worlds_were_named_learns_them_from_its_own_deep_line_alone(
    tmp_path: Path,
) -> None:
    """The deep record's own line of the same minute and size names an old night's worlds. No
    such line, or another size: never guessed. The record is only read."""
    line = "RED: SIMCITY RED, {} UTC. It lived {} seeded worlds. Full: seeds {} of 100.\n"
    told = (("2026-12-19 22:38", 40, "40-79"), ("2026-12-20 03:55", 20, "80-99"))
    record = tmp_path / command.JOB_RECORDS[0][1]
    record.write_text("RED: SIMCITY DIED, x\n" + "".join(line.format(*x) for x in told), "utf-8")
    was = record.read_bytes()
    simcity_night.keep(
        tmp_path,
        [_night(f"2026-12-{at}:14.5+00:00", 5, "") for at in ("19T22:38", "20T03:55", "20T04:55")],
    )
    assert [n.seeds for n in simcity_night.past(tmp_path)] == ["range(40, 80)", "", ""]
    assert record.read_bytes() == was


def test_the_same_rows_after_a_red_night_of_the_same_worlds_are_said_and_never_passed_in_silence(
    tmp_path: Path,
) -> None:
    """RB-352: 21 Dec's worlds are lived again that night beside their own red run, so nothing is
    new or doubled: green, and its words name each row still standing, each night until gone."""
    row, worlds = simcity_night.Finding, range(40)
    blank: dict[str, Any] = {f.name: () for f in fields(simcity_night.Night)}
    blank |= {"census": {}, "weeks": {}, "met": dict.fromkeys((None, *RANDOM_FAULTS), 0)}
    blank |= {"worlds": 40, "days": 1, "deaths": 0, "withheld": 16, "trips": 0, "at": NOW}

    def lived(at: datetime, rows: dict[str, simcity_night.Finding]) -> simcity_night.Night:
        made = simcity_night.Night(**cast("Any", blank | {"rows": rows, "alarms": ()}))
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
    assert lived(NOW, {**seen, "fresh": row(1, 3)}).again == (APART, "fresh")
    worse = lived(NOW, {**seen, APART: row(32, 19)})
    assert not worse.green and worse.again == (), "a row that rose is an alarm, not a repeat"
    gone = lived(NOW, {"left out: V": row(40, 0)})
    assert gone.green and gone.again == () and "UNEXPLAINED" not in gone.words()


def test_a_night_keeps_its_worlds_by_number_from_its_start(tmp_path: Path) -> None:
    simcity_night.begun(tmp_path, NOW, range(40, 80))
    assert [(n.seeds, n.worlds, n.verdict) for n in simcity_night.past(tmp_path)] == [
        ("range(40, 80)", 40, None)
    ]


def test_a_day_left_apart_by_an_earlier_fault_is_named_with_it_and_a_drift_with_no_fault_is_red() -> (  # noqa: E501 - the check name is fixed
    None
):
    """15 Dec: days the book stays apart after a planted fault carry its name; a drift has none."""
    apart, alike = SimpleNamespace(profit=None), SimpleNamespace(profit=Decimal(1))
    one = SimpleNamespace(seed=1, owing=(), left=(), stopped="")
    one.records, one.caused = (
        [alike, apart, apart, apart, alike],
        ["", "DISCONNECT", "", simcity.DAY, ""],
    )
    two = SimpleNamespace(seed=2, owing=(), left=(), stopped="")
    two.records, two.caused = [alike, apart, alike], ["", "", ""]
    rows = simcity._rows(cast("list[simcity.Account]", [one, two]), {})
    assert rows["book not the broker's, DISCONNECT"].count == 3
    assert rows[simcity.NO_FAULT] == simcity_night.Finding(1, 2)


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


def _holding(root: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Any, Any, date, list[Any]]:
    """A world seen for the first time whose desk holds 10 of one line under its stop, the book
    the broker's own fills: the life, a call that judges an unclean day, the day, and the book."""
    monkeypatch.setattr(simcity_world, "FAULTY", 10**9)
    life = simcity._Life(root, SHORT, ROOM, RATES, 0, Census(simcity.PATH))
    on = SHORT[YARDSTICK][40].day
    life.pretend.open(on)
    life.pretend.place(Order("o-1", YARDSTICK, 10, Decimal(50), Decimal(1), Decimal(1)))
    kept = list(life.pretend.fills())
    monkeypatch.setattr(book, "fills", lambda _: tuple(kept))
    monkeypatch.setattr(book, "positions", lambda _: {YARDSTICK.symbol: 10})

    def judged(*named: str) -> str:
        return life.proof(cast("Any", SimpleNamespace(profit=None, mismatches=named)), on)

    return life, judged, on, kept


def test_a_day_is_the_drills_own_only_when_the_drill_wrote_its_act_down_and_the_shares_are_equal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """His 21 Dec, "halt buys only for order-path faults": what is not shown to be the drill's is
    not. The stop it took is; so is that day with a real mismatch on it, not; nor with no act."""
    life, judged, _, _ = _holding(tmp_path, monkeypatch)
    line, door = YARDSTICK.symbol, life.pretend
    level = door.resting_stops()[line][1]
    assert judged(line) == "the drill wrote down no act behind it", "equal, and no cause told"
    door.cancel_stop(line)
    assert "not by the drill" in judged(line), "the stop is gone and the drill never said so"
    life.took(line)
    assert judged(line) == "" == judged(line), "the drill's own, and so the day after"
    assert judged(line, "GONE") == "the drill wrote down no act behind it", "a second line, untold"
    door.inject(line, 5)
    assert judged(line) == "the desk's shares are not the broker's", "a real one on the same day"
    door.inject(line, -5)
    door.inject("ZZZZ", 7)
    assert judged(line) == "the desk's shares are not the broker's", "on another line"
    door.inject("ZZZZ", -7)
    life.kept["a promise"] = False
    assert "promise" in judged(line)
    del life.kept["a promise"]
    door.put_stop_back(line, level)
    judged(line)
    door.cancel_stop(line)
    assert "not by the drill" in judged(line), "a stop rested since: losing that one is not its act"


def test_the_stop_the_drill_took_excuses_no_later_buy_and_no_order_left_or_doubled(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    life, judged, _, kept = _holding(tmp_path, monkeypatch)
    line, door = YARDSTICK.symbol, life.pretend
    life.took(line)
    door.cancel_stop(line)
    assert judged(line) == ""
    door._working["o-9"] = cast("Any", None)
    assert "left working" in judged(line)
    door._working.clear()
    door._received.append("o-1")
    assert "sent twice" in judged(line)
    door._received.pop()
    kept.append(replace(kept[0], execution_id="X-later", order_id="o-2"))
    assert "not by the drill" in judged(line), "sold and bought again: that buy's stop is owed"
    kept.clear()
    life.took(line)
    assert "not by the drill" in judged(line), "no buy to tie the act to: never guessed"


def test_a_close_or_a_rate_is_the_drills_only_on_the_day_and_line_it_wrote_down(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    life, judged, on, kept = _holding(tmp_path, monkeypatch)
    line, day, untold = YARDSTICK.symbol, on, "the drill wrote down no act behind it"
    close, rate = line + day_money.NO_CLOSE_OWED, line + day_money.NO_RATE_OWED
    fill = f"{line} {kept[0].execution_id}{day_money.NO_RATE_OWED}"
    life.acts = {("close", line, date(2000, 1, 3)), ("rate", "XXX", day)}
    assert judged(close) == judged(rate) == judged(fill) == untold
    life.acts = {("close", line, day)}
    assert judged(close) == "" and judged(rate) == untold
    life.acts = {("rate", YARDSTICK.currency, day)}
    assert judged(rate) == judged(fill) == "" and judged(close) == untold
    kept[0] = replace(kept[0], day=date(2000, 1, 3))
    assert judged(fill) == untold, "the fill's own day had its rate"
    life.acts = {("shares", line, day)}
    assert judged(line) == "", "shares it put there, gone by the day's end"


def test_a_night_says_how_many_unclean_days_are_shown_to_be_the_drills_and_why_the_rest_are_not(
    tmp_path: Path,
) -> None:
    """The words and the count of days agree with the worlds' own accounts, day by day."""
    account = simcity.live_world(tmp_path / "w", SHORT, ROOM, RATES, 3)
    assert len(account.unproved) == len(account.records)
    unclean = [r.profit is None for r in account.records]
    assert not any(why and not bad for why, bad in zip(account.unproved, unclean, strict=True))
    one = replace(account, unproved=("a planted why", *[""] * (len(unclean) - 1)))
    night = simcity.night(NOW, [replace(one, seed=5), replace(one, seed=9)], SHORT)
    assert night.unproved == {"a planted why": simcity_night.Finding(2, 5)}
    said = replace(night, withheld=7).words()
    assert "Of the 7 days the book was not the broker's, 5 are shown to be the drill's own" in said
    assert "not shown: a planted why (2, first world 5)" in said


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


AT_REST = "no order is left working at a day's end"  #: the load drill judges it by the next market


@dataclass(frozen=True)
class Drill:
    """What the load drill came to: the zoo rules it asked, the lines it asked them of, the
    orders answered late and each promise broken, by name."""

    rules: tuple[str, ...]
    lines: tuple[str, ...]
    late: int
    broken: tuple[str, ...]


class _Late(simcity_world._Counted):
    """The pretend broker with no drawn fault: each line's first order is answered working and
    fills at the open of that line's next market (Pretend's lagging)."""

    def __init__(self, archive: simcity_night.Archive, rng: Random) -> None:
        super().__init__(archive, rng)
        self._lagging = {line.symbol for line in archive}
        self.late, self.line_of = 0, dict[str, str]()

    def place(self, order: Order | Sale) -> Report:
        self.bought[order.line.symbol] += isinstance(order, Order)
        report = Pretend.place(self, order)
        self.late += order.order_id in self.working()
        self.line_of[order.order_id] = order.line.symbol
        return report


def load_drill(
    root: Path,
    archive: simcity_night.Archive,
    room: Settings,
    rates: simcity_world.Rates,
    planted: bool = False,
) -> Drill:
    """THE LOAD DRILL (root-blocker 237): one world lived under root in which every line's first
    order is answered late. Every daily zoo rule is asked of every line over the world's days; the
    desk's own zoo round sends orders for its zoo lines alone. An order waiting for its line's next
    market is expected; one still resting after it is named.
    planted: the line of the first late order is halted, so that order never fills."""
    life = simcity._Life(root, archive, room, rates, 0, Census(simcity.PATH))
    life.pretend = broker_ = _Late(life.market, life.rng)
    unfilled = _late_world(life, broker_, planted)
    asked = _ask_zoo(life.market)
    simcity._long_only(life)
    broken = [words for words, kept in life.kept.items() if not kept and words != AT_REST]
    rules, lines = ({pair[at] for pair in asked} for at in (0, 1))
    return Drill(tuple(sorted(rules)), tuple(sorted(lines)), broker_.late, (*broken, *unfilled))


def _late_world(life: simcity._Life, late: _Late, planted: bool) -> list[str]:
    """The drill's world lived day by day; each order still resting after its line's next market
    is named."""
    waiting, unfilled = dict[str, str](), list[str]()  #: waiting: order id to its line
    for on in sorted({b.day for bs in life.market.values() for b in bs if b.day > life.began}):
        late.open(on)
        traded = {line.symbol for line, bars in life.market.items() if on in {b.day for b in bars}}
        for order_id in [o for o, symbol in waiting.items() if symbol in traded]:
            del waiting[order_id]
            if order_id in late.working():
                unfilled.append(f"{order_id}: still resting after its line's next market, {on}")
        try:
            life.live(on)
        except ValueError as refusal:  #: the desk's own word that it cannot go on
            return [*unfilled, f"the desk stops on {on}, saying: {refusal}"]
        for order_id in set(late.working()) - waiting.keys():
            waiting[order_id] = late.line_of[order_id]
            if planted:
                late.halt(waiting[order_id])
                planted = False
    return unfilled


def _ask_zoo(market: simcity_night.Archive) -> set[tuple[str, str]]:
    """Every daily zoo rule asked of every line over its days, each pair asked."""
    with localcontext(strategy.ARITHMETIC):
        for name, rule in intraday.ZOO_DAILY.items():
            for line, bars in market.items():
                strategy._run(name, rule(), line.symbol, bars, False, None)
    return {(name, line.symbol) for name in intraday.ZOO_DAILY for line in market}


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
