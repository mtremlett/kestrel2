"""The audit's whole check: each price database through SQLite's integrity check, read only."""

from __future__ import annotations

import json
import linecache
import sqlite3
import sys
import types
from collections.abc import Iterator
from contextlib import closing
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from desk import (
    audit,
    bars,
    bars_parts,
    collector,
    lines,
    listing,
    store_parts,
    store_scope,
    venues,
)
from desk import store as store_module
from desk.bars_parts import StoreWait
from desk.lines import LINES, POLLED_LINES, POUND, Line
from desk.snapshot import DATABASES
from desk.spans import Timed
from desk.store import Bar
from desk.store import _clean as store_clean

DAY = date(2026, 12, 8)


def test_a_corrupted_price_database_is_named_red_by_the_whole_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every database held and whole: the line names each. One locked is not checked, never
    RED; a planted garbage page names that one RED, the whole ones not; a missing one is RED;
    a missing folder raises."""
    for name in DATABASES:
        with closing(sqlite3.connect(tmp_path / name)) as db, db:
            db.execute("CREATE TABLE bar (day TEXT PRIMARY KEY, close TEXT)")
            db.executemany(
                "INSERT INTO bar VALUES (?, ?)", ((f"d{i:05}", "1.5" * 20) for i in range(900))
            )
    assert audit.whole(tmp_path) == f"4 price databases whole: {', '.join(DATABASES)}"
    monkeypatch.setattr(audit, "WAIT", 0.01)
    with closing(sqlite3.connect(tmp_path / "market.db", isolation_level=None)) as writer:
        writer.execute("BEGIN EXCLUSIVE")
        with pytest.raises(OSError, match=r"^market\.db not checked whole: database is locked"):
            audit.whole(tmp_path)
    with (tmp_path / "bars.db").open("r+b") as raw:
        raw.seek(4096 * 3 + 200)
        raw.write(b"\xff" * 600)
    with pytest.raises(audit.Broken, match=r"^price databases not whole: bars\.db RED: ") as red:
        audit.whole(tmp_path)
    assert "market" not in str(red.value)
    (tmp_path / "market.db").unlink()
    with pytest.raises(audit.Broken, match=r"market\.db RED: missing; bars\.db RED: "):
        audit.whole(tmp_path)
    with pytest.raises(FileNotFoundError, match="no data folder"):
        audit.whole(tmp_path / "missing")


def _canary_store(root: Path, told: dict[str, str]) -> None:
    """A store holding SPY's and QQQ's close of DAY at 600, and the collector's `told` closes."""
    with bars.writing(root / bars.LIVE, bars.Source.IBKR) as held:
        for symbol in ("SPY", "QQQ"):
            line = next(x for x in LINES if x.symbol == symbol)
            held.days(line, [Bar(DAY, *(Decimal(600),) * 4, 1000)])
    with closing(sqlite3.connect(root / bars.HISTORY)) as db, db:
        for table in collector.SCHEMA:
            db.execute(table)
        for symbol, close in told.items():
            db.execute(
                "INSERT INTO fact VALUES (?, ?, ?, ?, ?)",
                (collector.PRICE, "tiingo", symbol, str(DAY), close),
            )


def test_a_canary_close_apart_from_its_second_source_is_red_naming_both(tmp_path: Path) -> None:
    """All lines agree within the store's tolerance: green with the count. A planted 3% gap is
    RED naming the line and both prices; no second opinion is UNKNOWN, never green."""
    _canary_store(tmp_path, {"SPY": "600.5", "QQQ": "600"})
    assert audit.canary(tmp_path, DAY) == "canary green: 2 lines agree on 2026-12-08"
    _canary_store(tmp_path / "gap", {"SPY": "618", "QQQ": "600"})
    with pytest.raises(
        audit.Broken, match=r"canary RED: SPY 2026-12-08 store 600.0000 against tiingo 618"
    ):
        audit.canary(tmp_path / "gap", DAY)
    _canary_store(tmp_path / "none", {})
    with pytest.raises(audit.Unknown, match="no second opinion for 2026-12-08"):
        audit.canary(tmp_path / "none", DAY)


def test_a_canary_close_in_pence_is_read_in_the_unit_the_broker_lists_its_line_in(
    tmp_path: Path,
) -> None:
    """21 Dec 2026: SGLN's 5534 pence beside the store's 55.39 pounds halted buying. By the
    broker's kept unit it agrees, as VUAG in pounds does; a store a hundred times out, a pounds
    line told in pence stays RED, and with no kept unit a price is refused by name, RED too."""
    kept = tmp_path / "desk" / listing.KEPT / "2026-12-08.json"
    kept.parent.mkdir(parents=True)
    row = {"contract": "1", "exchange": "LSEETF", "steps": [["0", "0.01"]]}
    rows = {"SGLN": row | {"magnifier": 100}, "VUAG": row | {"magnifier": 1}}
    kept.write_text(json.dumps(rows), encoding="utf-8")
    _canary_store(tmp_path, {"SGLN": "5534", "VUAG": "110.68"})

    def store(symbol: str, close: str) -> None:
        line = next(x for x in LINES if x.symbol == symbol)
        with bars.writing(tmp_path / bars.LIVE, bars.Source.IBKR) as held:
            held.days(line, [Bar(DAY, *(Decimal(close),) * 4, 1000)])

    store("SGLN", "55.39")
    store("VUAG", "110.64")
    assert audit.canary(tmp_path, DAY) == "canary green: 2 lines agree on 2026-12-08"
    with closing(sqlite3.connect(tmp_path / bars.HISTORY)) as db, db:
        db.execute("UPDATE fact SET value = '11068' WHERE subject = 'VUAG'")
    with pytest.raises(audit.Broken, match=r"^canary RED: VUAG 2026-12-08 store \S+ against"):
        audit.canary(tmp_path, DAY)
    with closing(sqlite3.connect(tmp_path / bars.HISTORY)) as db, db:
        db.execute("UPDATE fact SET value = '110.68' WHERE subject = 'VUAG'")
        db.execute("UPDATE fact SET value = '55.34' WHERE subject = 'SGLN'")
    with pytest.raises(audit.Broken, match=r"^canary RED: SGLN 2026-12-08 store 55\.39"):
        audit.canary(tmp_path, DAY)
    kept.unlink()
    with closing(sqlite3.connect(tmp_path / bars.HISTORY)) as db, db:
        db.execute("UPDATE fact SET value = '5534' WHERE subject = 'SGLN'")
    with pytest.raises(
        audit.Broken, match=r"^canary RED: SGLN 2026-12-08: tiingo's 5534 refused: "
    ):
        audit.canary(tmp_path, DAY)


def test_a_second_audit_with_nothing_changed_reads_no_lines_bars(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A second audit with nothing changed answers the same line and reads no line's bars; one
    restated line is read again alone; a changed rule reads every line."""
    store, ten = tmp_path / "bars.db", Decimal(10)
    days = [Bar(DAY - timedelta(n), ten, ten + 1, ten - 1, ten, 5) for n in range(4)]
    with bars.writing(store) as round_:
        for line in LINES[:3]:
            round_.daily(line, days)
    first, read = audit.audit(store), []

    def spy(path: Path, line: Line) -> tuple[Bar, ...]:
        read.append(line)
        return bars.daily(path, line)

    monkeypatch.setattr("desk.audit.daily", spy)
    assert audit.audit(store) == first
    assert read == []
    with bars.writing(store) as round_:
        round_.daily(LINES[1], [replace(days[0], close=ten + 1, high=ten + 2)])
    assert audit.audit(store) == first
    assert read == [LINES[1]]
    monkeypatch.setattr(audit, "_rules", lambda: "another rule")
    audit.audit(store)
    assert len(read) == 4
    (store.with_name("audit_lines.json")).write_text('{"rules": "x"', encoding="utf-8")
    assert audit.audit(store) == first
    assert len(read) == 7


def test_an_edit_beside_the_bars_rules_keeps_every_lines_audit_and_a_lines_own_facts_judge_it_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The audit's key files changed on every day from 19 Dec (desk/lines.py seven times), so
    each morning's audit judged every line again and none of eight runs finished in its three
    hours (root-blocker row 603). An edit to the master or the audit's own telling keeps each
    line's judgement; a change to one line's facts judges that line alone again; a change to a
    rule that judges a bar still judges every line again."""
    store, ten = tmp_path / "bars.db", Decimal(10)
    days = [Bar(DAY - timedelta(n), ten, ten + 1, ten - 1, ten, 5) for n in range(4)]
    with bars.writing(store) as round_:
        for line in LINES[:3]:
            round_.daily(line, days)
    first, read = audit.audit(store), []

    def spy(path: Path, line: Line) -> tuple[Bar, ...]:
        read.append(line)
        return bars.daily(path, line)

    def edited(module: Any) -> None:
        copy = tmp_path / f"edited_{Path(str(module.__file__)).name}"
        source = Path(str(module.__file__)).read_text(encoding="utf-8")
        copy.write_text(source + "\n# an edit beside the rules\n", encoding="utf-8")
        monkeypatch.setattr(module, "__file__", str(copy))

    monkeypatch.setattr("desk.audit.daily", spy)
    for module in (lines, audit):
        edited(module)
    assert audit.audit(store) == first
    assert read == [], read
    real, moved = lines.held, LINES[1]

    def held(venue: str, symbol: str) -> Line:
        one = real(venue, symbol)
        if (venue, symbol) != (moved.venue, moved.symbol):
            return one
        return replace(one, real_moves=frozenset({(DAY, Decimal("0.5"))}))

    monkeypatch.setattr(lines, "held", held)
    audit.audit(store)
    assert [one.symbol for one in read] == [moved.symbol], read


def test_an_edit_in_the_store_files_outside_the_code_that_judges_a_bar_keeps_every_lines_audit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Seven merges to the store's files since 17 Dec each threw away every kept answer, so no
    audit finished (RB-877): an edit that judges no bar keeps each line's answer; a change to
    the code that judges a bar still judges every line again."""
    day, ten = DAY, Decimal(10)
    held = tmp_path / "bars.db"
    days = [Bar(day - timedelta(n), ten, ten + 1, ten - 1, ten, 5) for n in range(4)]
    with bars.writing(held) as round_:
        for line in LINES[:3]:
            round_.daily(line, days)
    first, read = audit.audit(held), []

    def spy(path: Path, line: Line) -> tuple[Bar, ...]:
        read.append(line)
        return bars.daily(path, line)

    def rewritten(module: Any, name: str) -> None:
        """Another body under the name, still the module's own: a real edit of that function."""

        def other(*args: Any) -> Any:
            return args[0] if args else None

        other.__module__, other.__qualname__ = module.__name__, name
        monkeypatch.setattr(module, name, other)

    monkeypatch.setattr("desk.audit.daily", spy)
    for module, unreached in ((bars, "writing"), (store_module, "judge")):
        rewritten(module, unreached)
    assert audit.audit(held) == first
    assert read == [], read

    monkeypatch.setattr(store_module, "STRETCH", Decimal("0.5"))
    audit.audit(held)
    assert len(read) == 3, read
    for module, name in ((store_module, "_once"), (bars_parts, "_near")):
        rewritten(module, name)
        audit.audit(held)
        assert len(read) == 3 * (2 + (name == "_near")), read


def test_an_edit_to_store_code_the_audit_never_calls_keeps_every_lines_answer_and_a_changed_rule_judges_all_again(  # noqa: E501 - the box's named check
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The audit's key was the whole text of five store modules, edited seven times from 17 Dec,
    so no nightly audit finished (root-blocker row 877). An edit the audit's judging never reaches
    keeps every line's answer; a changed rule it calls judges every line again."""
    held, ten = tmp_path / "bars.db", Decimal(10)
    days = [Bar(DAY - timedelta(n), ten, ten + 1, ten - 1, ten, 5) for n in range(4)]
    with bars.writing(held) as round_:
        for line in LINES[:3]:
            round_.daily(line, days)
    first, rules, read = audit.audit(held), audit._rules(), []

    def spy(path: Path, line: Line) -> tuple[Bar, ...]:
        read.append(line)
        return bars.daily(path, line)

    monkeypatch.setattr("desk.audit.daily", spy)
    for module, unreached in (
        (store_module, "judge"),
        (store_parts, "upto"),
        (store_scope, "window_start"),
        (venues, "events"),
        (bars, "writing"),
    ):
        monkeypatch.setattr(module, unreached, lambda *_: 1)
    assert audit._rules() == rules
    assert audit.audit(held) == first
    assert read == [], read

    def stricter(line: Line, every: list[Bar], end: date, now: date) -> object:
        kept, faults = store_clean(line, every, end, now)
        return kept, faults

    monkeypatch.setattr(audit, "cleaned", stricter)
    assert audit._rules() != rules
    monkeypatch.undo()
    assert "0x" not in audit._judging_code(audit._JUDGED, (audit._audited,)), "an address"
    monkeypatch.setattr(venues, "_easter", lambda *_: date(2026, 4, 6))
    assert audit._rules() != rules, "a holiday rule must move the key"
    monkeypatch.setattr("desk.audit.daily", spy)
    audit.audit(held)
    assert len(read) == 3, read


def test_the_judging_key_moves_on_a_helper_body_or_number_edit_and_not_on_set_order(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A helper's changed body or a changed upper-case number moves the key; a set constant
    gives the same text however it was built (hash order differs between processes)."""

    class Ordered(frozenset[str]):
        """A set whose text and iteration follow the order given, as another process's would."""

        order: tuple[str, ...] = ()

        def __iter__(self) -> Iterator[str]:
            return iter(self.order)

        def __repr__(self) -> str:
            return "Ordered" + repr(self.order)

    def key(body: str, number: int, names: tuple[str, ...], deep: str = "return x") -> str:
        module = types.ModuleType("judge")
        module.__dict__["Ordered"] = Ordered
        source = (
            f"LIMIT = {number}\nNAMES = Ordered({names!r})\n"
            f"def _deep(x):\n    {deep}\n"
            "class Holder:\n    @staticmethod\n    def _far(x):\n        return _deep(x)\n"
            f"def _near(x):\n    {body} and LIMIT and NAMES and Holder._far(x)\n"
        )
        Ordered.order = names
        module.__dict__["__name__"], module.__file__ = "judge", "judge.py"
        exec(compile(source, "judge.py", "exec"), module.__dict__)  # noqa: S102 - a tiny fixture
        monkeypatch.setitem(sys.modules, "judge", module)
        linecache.cache["judge.py"] = (len(source), None, source.splitlines(True), "judge.py")
        return audit._judging_code((module,), (module.__dict__["_near"],))

    base = key("return x", 1, ("a", "b"))
    assert key("return not x", 1, ("a", "b")) != base
    assert key("return x", 2, ("a", "b")) != base
    assert key("return x", 1, ("b", "a")) == base
    assert key("return x", 1, ("a", "b"), "return not x") != base


def test_a_studied_leveraged_line_is_audited_on_its_own_facts_never_as_a_plain_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A held three-times studied line's real 30% day is no fault, and it is judged as the
    master's three-times line; a ticker the master does not hold is judged as a plain one."""
    store, ten, up = tmp_path / "bars.db", Decimal(10), Decimal(13)
    days = [Bar(DAY - timedelta(n), ten, ten + 1, ten - 1, ten, 5) for n in (11, 8, 7, 6)]
    days += [Bar(DAY - timedelta(n), ten, up + 1, ten - 1, up, 5) for n in (5, 4, 1, 0)]
    studied = next(x for x in POLLED_LINES if x.symbol == "3AMD")
    with bars.writing(store) as round_:
        round_.daily(studied, days)
        round_.daily(replace(studied, symbol="ZZZZ", leverage=1), days)
    judged: list[Line] = []

    def spy(line: Line, *rest: Any) -> Any:
        judged.append(line)
        return store_clean(line, *rest)

    monkeypatch.setattr("desk.audit.cleaned", spy)
    assert audit._audited(store, "LSE", "3AMD", bars.DAILY) == (8, [], 0)
    audit._audited(store, "LSE", "ZZZZ", bars.DAILY)
    assert [(x.symbol, x.leverage) for x in judged] == [("3AMD", 3), ("ZZZZ", 1)]
    assert judged[0] is studied


def test_an_audit_refused_by_a_held_database_names_its_holder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Root-blocker row 357: the store audit's own 'database is locked' named no holder (21 Dec)."""
    with bars.writing(tmp_path / bars.LIVE, bars.Source.IBKR):
        pass  # both databases exist
    monkeypatch.setattr(audit, "WAIT", 0.2)
    held = tmp_path / bars.LIVE
    held.with_name(held.name + ".holder").write_text("pid 4242 job greenkeeper source ibkr")
    with closing(sqlite3.connect(held, isolation_level=None)) as writer:
        writer.execute("PRAGMA locking_mode = EXCLUSIVE")
        writer.execute("BEGIN EXCLUSIVE")
        writer.execute("DELETE FROM held")
        with pytest.raises(StoreWait, match="pid 4242 job greenkeeper"):
            audit.audit(held)


def test_a_daily_line_that_moves_over_a_quarter_on_the_day_its_price_source_changes_is_named_by_the_audit(  # noqa: E501 - the box's named check
    tmp_path: Path,
) -> None:
    """EWU's history held dividend-adjusted rows of one source beside traded ones of another, a
    false 35% fall on the day they meet that the judge read as a real one (root-blocker row 744,
    24 Dec). A plain line's close moving over a quarter on the day its rows' source changes is
    named by the audit with the day and both sources; a 20% move there is not, nor a 35% move
    the line records as real."""
    store, ten, tick = tmp_path / "bars.db", Decimal(10), Decimal("0.05")
    old, new = (11, 8, 7, 6), (5, 4, 1, 0)
    joined = DAY - timedelta(5)

    def bar(n: int, close: Decimal) -> Bar:
        return Bar(DAY - timedelta(n), close, close + tick, close - tick, close, 5)

    spliced, mild = Line("ZZSP", "LSE", "GBP", 1), Line("ZZOK", "LSE", "GBP", 1)
    with bars.writing(store, bars.Source.ARCHIVE) as round_:
        for line in (spliced, mild):
            round_.daily(line, [bar(n, ten) for n in old])
    with bars.writing(store, bars.Source.IBKR) as round_:
        round_.daily(spliced, [bar(n, Decimal("6.5")) for n in new])
        round_.daily(mild, [bar(n, Decimal(8)) for n in new])
    count, found, _ = audit._audited(store, "LSE", "ZZSP", bars.DAILY)
    assert count == 8
    named = [what for what in found if joined.isoformat() in what]
    assert len(named) == 1, found
    assert bars.Source.IBKR.value in named[0], named
    assert bars.Source.ARCHIVE.value in named[0], named
    assert audit._audited(store, "LSE", "ZZOK", bars.DAILY) == (8, [], 0)
    real = replace(spliced, real_moves=frozenset({(joined, Decimal("6.5"))}))
    with pytest.MonkeyPatch.context() as patch:
        for held in (real, replace(spliced, leverage=3)):
            patch.setattr(audit, "line_of", lambda *_, held=held: held)
            assert audit._audited(store, "LSE", "ZZSP", bars.DAILY) == (8, [], 0), held


def test_a_lines_daily_bars_are_judged_once_and_its_intraday_spans_never_counted_as_them(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A line holding daily, hourly and one-minute bars: its daily bars are read and judged
    once, never again under each other span it holds, and the report names the two other spans
    as not audited, counting only the four daily bars it judged."""
    store, ten, line = tmp_path / "bars.db", Decimal(10), LINES[0]
    days = [Bar(DAY - timedelta(n), ten, ten + 1, ten - 1, ten, 5) for n in range(4)]
    hour = datetime(2026, 12, 8, 15, tzinfo=UTC)
    with bars.writing(store) as round_:
        round_.daily(line, days)
        round_.timed(line, "1h", [Timed("1h", hour, ten, ten + 1, ten - 1, ten, 5)])
        round_.timed(line, "1m", [Timed("1m", hour, ten, ten + 1, ten - 1, ten, 5)])
    read: list[Line] = []

    def spy(path: Path, held: Line) -> tuple[Bar, ...]:
        read.append(held)
        return bars.daily(path, held)

    monkeypatch.setattr("desk.audit.daily", spy)
    told = audit.audit(store)
    assert read == [line]
    assert told.startswith("bars audit: 3 lines, 4 bars")
    assert "2 lines not audited" in told


@pytest.mark.parametrize(
    "source",
    [
        "def _near(x, tol=LIMIT):\n    return x\n",
        "def _near(x, *, tol=LIMIT):\n    return x\n",
        "class Holder:\n    CAP = LIMIT\n\n    def go(self):\n        return 1\n"
        "def _near(x):\n    return Holder().go()\n",
    ],
)
def test_a_number_held_only_as_a_default_or_class_attribute_moves_the_key(
    source: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A constant reached through a default argument or a class body is in the key."""

    def key(number: int) -> str:
        module = types.ModuleType("judge2")
        module.__dict__["__name__"], module.__file__ = "judge2", "judge2.py"
        text = f"LIMIT = {number}\n{source}"
        exec(compile(text, "judge2.py", "exec"), module.__dict__)  # noqa: S102 - a tiny fixture
        monkeypatch.setitem(sys.modules, "judge2", module)
        linecache.cache["judge2.py"] = (len(text), None, text.splitlines(True), "judge2.py")
        return audit._judging_code((module,), (module.__dict__["_near"],))

    assert key(1) != key(2)


def test_an_audit_stopped_short_keeps_its_answers_names_the_lines_unanswered_and_the_next_run_finishes_it(  # noqa: E501 - the box's named check
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """26 Dec: 17 audits since 17 Dec killed at their three hours with no report (RB-877). A run
    out of time stops itself, keeps what it judged and names the lines left; the next run judges
    only those, and the two give the report one whole run gives."""
    ten = Decimal(10)
    days = [Bar(DAY - timedelta(n), ten, ten + 1, ten - 1, ten, 5) for n in range(4)]
    stores = []
    for name in ("cut", "whole"):
        (tmp_path / name).mkdir()
        store = tmp_path / name / "bars.db"
        with bars.writing(store) as round_:
            for line in LINES[:3]:
                round_.daily(line, days)
        stores.append(store)
    cut, whole = stores
    whole_report = audit.audit(whole)
    assert "not yet answered" not in whole_report
    read: list[Line] = []

    def spy(path: Path, line: Line) -> tuple[Bar, ...]:
        read.append(line)
        return bars.daily(path, line)

    monkeypatch.setattr("desk.audit.daily", spy)
    first = audit.audit(cut, stop=lambda: len(read) >= 2)
    assert len(read) == 2
    assert "1 lines not yet answered" in first, first
    assert first != whole_report
    assert audit.audit(cut) == whole_report
    assert sorted(line.symbol for line in read) == sorted(line.symbol for line in LINES[:3])


def test_the_audit_names_a_pound_lines_day_that_moves_by_the_days_pound_rate(
    tmp_path: Path,
) -> None:
    """IITU, 24 Nov 2015: a pound fund's close falls by the day's pound rate, 1.51, a day kept
    in dollars (RB-919). The whole-store audit names that day; a pound fund's real fall of a
    fifth is not named a dollar day."""
    days = [d for d in (date(2015, 11, 16) + timedelta(n) for n in range(14)) if d.weekday() < 5]
    tick = Decimal("0.001")

    def bar(day: date, close: str) -> store_module.Bar:
        price = Decimal(close)
        return store_module.Bar(day, price, price + tick, price - tick, price, 1000)

    dollars, fifth = Line("ZZDL", "LSE", "GBP", 1), Line("ZZFF", "LSE", "GBP", 1)
    store = tmp_path / "bars.db"
    with bars.writing(store, bars.Source.ARCHIVE) as round_:
        round_.days(POUND, [bar(d, "1.5100") for d in days])
    with bars.writing(store, bars.Source.STOOQ_DAILY) as round_:
        round_.days(dollars, [bar(d, "5.0330" if n < 4 else "3.3331") for n, d in enumerate(days)])
        round_.days(fifth, [bar(d, "5.00" if n < 4 else "4.00") for n, d in enumerate(days)])
    _, found, _ = audit._audited(store, "LSE", "ZZDL", bars.DAILY)
    named = [w for w in found if days[4].isoformat() in w and "pound" in w.lower()]
    assert len(named) == 1, found
    _, real, _ = audit._audited(store, "LSE", "ZZFF", bars.DAILY)
    assert not [w for w in real if "pound" in w.lower()], real


def test_the_audit_names_dollar_days_by_the_stores_one_rule_and_its_number_moves_the_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RB-919: the audit's dollar days are the store's own (store_parts.pound_days and its
    POUND_DAY), so a day the line records as a change of quote is not named, and a change to
    that one number moves the key that keeps each line's answer."""
    days = [d for d in (date(2015, 11, 16) + timedelta(n) for n in range(14)) if d.weekday() < 5]
    tick = Decimal("0.001")

    def bar(day: date, close: str) -> store_module.Bar:
        price = Decimal(close)
        return store_module.Bar(day, price, price + tick, price - tick, price, 1000)

    plain = Line("ZZDL", "LSE", "GBP", 1)
    store = tmp_path / "bars.db"
    with bars.writing(store, bars.Source.ARCHIVE) as round_:
        round_.days(POUND, [bar(d, "1.5100") for d in days])
    with bars.writing(store, bars.Source.STOOQ_DAILY) as round_:
        round_.days(plain, [bar(d, "5.0330" if n < 4 else "3.3331") for n, d in enumerate(days)])
    on_day = days[4].isoformat()

    monkeypatch.setattr(audit, "line_of", lambda *_: plain)
    _, found, _ = audit._audited(store, "LSE", "ZZDL", bars.DAILY)
    assert len([w for w in found if on_day in w and "dollar" in w.lower()]) == 1, found

    requoted = Line("ZZDL", "LSE", "GBP", 1, requoted=frozenset({days[4]}))
    monkeypatch.setattr(audit, "line_of", lambda *_: requoted)
    _, found, _ = audit._audited(store, "LSE", "ZZDL", bars.DAILY)
    assert not [w for w in found if on_day in w and "dollar" in w.lower()], found

    assert not hasattr(audit, "DOLLAR_DAY"), "one home for the dollar-day number"
    before = audit._rules()
    monkeypatch.setattr(store_parts, "POUND_DAY", Decimal("0.05"))
    assert audit._rules() != before


def test_the_audit_names_a_free_sources_untraded_day_between_two_traded_days(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RB-1108: a day nobody traded, between two traded days, is a doubtful price and named."""
    days = [date(2026, 11, n) for n in (9, 10, 11, 12, 13)]
    close, tick = Decimal("1.500"), Decimal("0.001")
    held = [
        store_module.Bar(d, close, close + tick, close - tick, close, v)
        for d, v in zip(days, (1000, 0, 1000, 1000, 0), strict=True)
    ]
    plain = Line("ZZNT", "LSE", "GBP", 1)
    monkeypatch.setattr(audit, "line_of", lambda *_: plain)
    named = {}
    for source in (bars.Source.ARCHIVE, bars.Source.IBKR):
        store = tmp_path / f"{source.name}.db"
        with bars.writing(store, source) as round_:
            round_.days(plain, held)
        _, found, _ = audit._audited(store, "LSE", "ZZNT", bars.DAILY)
        named[source] = [w for w in found if "no trade" in w]

    assert len(named[bars.Source.ARCHIVE]) == 1, named
    assert days[1].isoformat() in named[bars.Source.ARCHIVE][0], named
    assert "1.5" in named[bars.Source.ARCHIVE][0], named
    assert named[bars.Source.IBKR] == [], named


def test_days_older_than_the_calendar_are_counted_apart_and_never_told_as_faults(
    tmp_path: Path,
) -> None:
    """RB-603: a day no calendar of the store covers cannot be judged, so it is no fault; it is
    counted in words. A bar on a day the market was shut stays a fault, named as today."""
    store, line = tmp_path / "bars.db", LINES[0]

    def bar(on: date, price: int) -> Bar:
        ten = Decimal(price)
        return Bar(on, ten, ten + 1, ten - 1, ten, 5)

    old = [bar(date(1989, 5, day), 10 + day % 2) for day in (2, 3, 4)]
    shut = bar(date(2026, 12, 5), 11)  # a Saturday
    new = [bar(DAY - timedelta(1), 10), bar(DAY, 11)]
    with bars.writing(store) as round_:
        round_.daily(line, [*old, bar(date(2026, 12, 4), 10), *new])
    told = audit.audit(store)
    assert told.startswith("bars audit: 1 lines, 6 bars, 0 faults"), told
    assert "3 bars older than the calendar" in told, told
    with bars.writing(store) as round_:
        round_.daily(line, [shut])
    told = audit.audit(store)
    assert "7 bars, 1 faults (1 is not a closed session" in told, told
    assert "3 bars older than the calendar" in told, told
