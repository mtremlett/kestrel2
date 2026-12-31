"""The replay of the halting checks over a small store of 21 sessions, SGLN told in pence from
one day on, as the real collector's was."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from desk import audit, bars, collector, command, listing, venues
from desk.lines import LINES
from desk.store import AGREE, Bar
from lab import halting_replay

DAYS = venues.sessions("LSE", date(2026, 11, 20), date(2026, 12, 18))
PENCE = DAYS[5]  #: the first day the source tells SGLN in pence
NOW = datetime(2026, 12, 21, 21, tzinfo=UTC)
WRONG, MUTE = DAYS[12], DAYS[14]  #: a night's check that found a wrong price; one with no verdict
SILENT = (
    "RED: VUAG 2026-12-10: the broker gave no bar to check against: "
    "Refused(reason='VUAG: no 1d bars heard in 45 s of asking', holds_none=False)"
)
LAST = command._last  #: the desk's own, kept before a test plants another


def _before_6484(data: Path, day: date) -> str:
    """The price canary as it stood before #6484: a source's price read as pounds, whatever its
    unit (desk/audit.py at 52fb0edc~1; its words for an unheld close left out)."""
    with closing(sqlite3.connect(f"{(data / bars.HISTORY).as_uri()}?mode=ro", uri=True)) as db:
        told = db.execute(
            "SELECT subject, source, value FROM fact WHERE kind = ? AND at = ? ORDER BY 1, 2",
            (collector.PRICE, str(day)),
        ).fetchall()
    red = []
    for symbol, source, value in told:
        held = audit._close_of(data, symbol, day)
        assert held is not None
        if abs(Decimal(value) / held - 1) > AGREE:
            red.append(f"{symbol} {day} store {held} against {source} {value}")
    if red:
        raise audit.Broken(f"canary RED: {'; '.join(red)}")
    return "canary green"


@pytest.fixture
def data(tmp_path: Path) -> Path:
    """Two lines held on every session, a second source, a kept listing, the jobs' records and
    an order test in each market after every session but one."""
    with bars.writing(tmp_path / bars.LIVE, bars.Source.IBKR) as held:
        for symbol, close in (("SGLN", "55.39"), ("VUAG", "110.64")):
            line = next(x for x in LINES if x.symbol == symbol)
            held.days(line, [Bar(day, *(Decimal(close),) * 4, 1000) for day in DAYS])
    with closing(sqlite3.connect(tmp_path / bars.HISTORY)) as db, db:
        for table in collector.SCHEMA:
            db.execute(table)
        for day in DAYS:
            told = {"SGLN": "5534" if day >= PENCE else "55.34", "VUAG": "110.68"}
            db.executemany(
                "INSERT INTO fact VALUES (?, 'eodhd', ?, ?, ?)",
                [(collector.PRICE, symbol, str(day), close) for symbol, close in told.items()],
            )
    listings = tmp_path / "desk" / listing.KEPT
    listings.mkdir(parents=True)
    row = {"contract": "1", "exchange": "LSEETF", "steps": [["0", "0.01"]]}
    for day, unit in ((DAYS[0], 1), (PENCE, 100)):  # SGLN listed in pounds, then in pence
        rows = {"SGLN": row | {"magnifier": unit}, "VUAG": row | {"magnifier": 1}}
        (listings / f"{day}.json").write_text(json.dumps(rows), encoding="utf-8")
    tapes = tmp_path / command.RECORD_HOMES["trades"]
    tapes.mkdir()
    for day in DAYS:
        if day != DAYS[10]:
            (tapes / f"trades-london-{day:%Y%m%d}-1005.csv").touch()
            (tapes / f"trades-us-{day:%Y%m%d}-1505.csv").touch()
    said = dict.fromkeys(DAYS[3:], "green") | {WRONG: "RED: a close is wrong", MUTE: SILENT}
    nights = "".join(f"{words} at {day}T23:45Z\n" for day, words in said.items())
    (tmp_path / "quality.record").write_text(f"green\n{nights}", encoding="utf-8")
    return tmp_path


def _states(data: Path, name: str) -> dict[date, str]:
    days = halting_replay.sessions(data, NOW)
    return {day: halting_replay.answer(name, data, day)[0] for day in days}


def test_the_canary_before_its_unit_fix_goes_red_on_its_first_pence_line(
    data: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RB-361's proof: the canary before #6484 is GREEN until the first session a line is told in
    pence and RED from it, naming the line; the canary as it is, is GREEN on all 20."""
    now = _states(data, command.CANARY)
    assert list(now) == list(DAYS[-20:])
    assert set(now.values()) == {"GREEN"}
    monkeypatch.setattr(audit, "canary", _before_6484)
    old = _states(data, command.CANARY)
    assert next(day for day, state in old.items() if state == "RED") == PENCE
    assert all(state == ("RED" if day >= PENCE else "GREEN") for day, state in old.items())
    said = halting_replay.answer(command.CANARY, data, PENCE)[1]
    assert said.startswith(f"canary RED: SGLN {PENCE} store 55.39")


def test_each_check_is_asked_as_of_the_next_trading_morning(data: Path) -> None:
    """A tape, a green or a red kept later is not seen by an earlier morning; a day with no
    second source, or a record not yet begun, is UNKNOWN, never GREEN."""
    tests = _states(data, command.ORDER_TEST)
    assert [day for day, state in tests.items() if state == "RED"] == [DAYS[10]]
    quality = _states(data, command.QUALITY)
    assert [day for day, state in quality.items() if state == "RED"] == [WRONG]
    unknown = [day for day, state in quality.items() if state == "UNKNOWN"]
    assert unknown == [DAYS[1], DAYS[2], MUTE]
    with closing(sqlite3.connect(data / bars.HISTORY)) as db, db:
        db.execute("DELETE FROM fact WHERE at = ?", (str(PENCE),))
    assert _states(data, command.CANARY)[PENCE] == "UNKNOWN"


def test_a_stale_answer_is_red_in_the_replay_exactly_when_the_desk_halts_on_it(
    data: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The replay asks the desk's one rule (`command.halts`), which the pre-flight halts by. A
    price check the broker was silent to, though in REDS by name, halts nothing: UNKNOWN. Were
    the rule to halt on it, the replay says RED and the record is refused with no reason."""
    name, day = command.QUALITY, MUTE
    assert name in command.REDS
    assert not command.halts(name, command.Stale("old"))
    assert not command.halts(command.CANARY, audit.Unknown("no second opinion"))
    assert command.halts(name, ValueError("RED"))
    assert halting_replay.answer(name, data, day)[0] == "UNKNOWN"
    monkeypatch.setattr(command, "halts", lambda *_: True)
    assert halting_replay.answer(name, data, day)[0] == "RED"
    wrong = halting_replay.faults(halting_replay.replay(data, NOW, {})[1])
    assert f"{name} {day}: RED with no reason written" in wrong


def test_a_red_is_refused_until_explained_and_again_when_the_code_changes(
    data: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The command answers 1 and names each RED with no reason; explained, 0; a changed check
    loses its reasons. The record holds no price, and the data folder is left as it was."""
    path = data.parent / f"{data.name}-replays.json"
    before = {file: file.stat().st_mtime_ns for file in data.rglob("*") if file.is_file()}
    assert halting_replay.main(["--record"], data, NOW, path) == 1
    assert f"REFUSED the order test {DAYS[10]}: RED with no reason" in capsys.readouterr().out
    kept = halting_replay.recorded(path)
    assert "55.3" not in json.dumps(kept)
    for row in kept.values():
        row["reds"] = dict.fromkeys(row["reds"], "the reason")
    path.write_text(json.dumps(kept), encoding="utf-8")
    assert halting_replay.main(["--record"], data, NOW, path) == 0
    assert halting_replay.main([], data, NOW, path) == 0
    monkeypatch.setattr(command, "_last", lambda today: LAST(today))  #: another body, one answer
    assert halting_replay.main([], data, NOW, path) == 1
    assert f"REFUSED the order test {DAYS[10]}: RED with no reason" in capsys.readouterr().out
    after = {file: file.stat().st_mtime_ns for file in data.rglob("*") if file.is_file()}
    assert {f: at for f, at in after.items() if f.suffix not in {".db-shm", ".db-wal"}} == before
