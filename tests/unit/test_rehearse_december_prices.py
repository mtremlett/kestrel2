"""December's two price faults (11, 15), each lived through the desk's own step."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from test_collector_sessions import _vendors
from test_rehearse_stalls import scripted
from test_running import DIP, ID, MON, _desk

from desk import bars, collector, command, listing, rehearse
from desk.lines import LINES
from desk.running_notes import Desk
from desk.store import Bar

ROUND = timedelta(minutes=5)
FRI, READY = date(2026, 11, 13), MON.replace(hour=7, minute=15)
SCENES = {
    11: "test_a_close_told_in_pence_is_no_false_red_and_a_store_a_hundred_times_out_still_is_red",
    15: "test_prices_are_collected_for_the_session_just_ended_and_the_monday_check_reads_them",
}


def _kept(root: Path, closes: dict[str, str], pence: int) -> None:
    """The store's own closes of Thursday and Friday, and the broker's kept unit of each line."""
    lines = [line for line in LINES if line.symbol in closes]
    with bars.writing(root / bars.LIVE, bars.Source.IBKR) as held:
        for line in lines:
            close = Decimal(closes[line.symbol])
            held.days(line, [Bar(d, *(close,) * 4, 1000) for d in (FRI - timedelta(1), FRI)])
    row = {"contract": "1", "exchange": "LSEETF", "steps": [["0", "0.01"]], "magnifier": pence}
    file = root / "desk" / listing.KEPT / f"{FRI}.json"
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps({line.symbol: row for line in lines}), encoding="utf-8")


def _canary(patch: pytest.MonkeyPatch, desk: Desk) -> tuple[str, str]:
    """What Monday's 07:15 pre-flight says of its price check: found wrong, and found ready."""
    patch.setattr(command, "_git", lambda *_: (0, ""))
    patch.setattr(command, "_rungs", lambda _root, _now: "played")
    wrong, _, ready = command.preflight(desk, {}, READY)[1].partition(" Ready: ")
    name = f"{command.CANARY}: "
    red, green = (said.partition(name)[2].partition("; ")[0] for said in (wrong, ready))
    return red, green


def test_a_close_told_in_pence_is_no_false_red_and_a_store_a_hundred_times_out_still_is_red(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """21 Dec: SGLN's 5534 pence, set against the store's 55.39 pounds, read as a red."""
    scripted(monkeypatch, accepts=ID, fills=False)
    for name, close in (("true", "55.39"), ("apart", "5539")):
        root = tmp_path / name
        desk, _ = _desk(root / "desk", IITU=DIP, AAPL=DIP, SMGB=DIP)
        _kept(root, {"SGLN": close}, pence=100)
        with closing(sqlite3.connect(root / bars.HISTORY)) as db, db:
            for table in collector.SCHEMA:
                db.execute(table)
            told = (collector.PRICE, "eodhd", "SGLN", str(FRI), "5534")
            db.execute("INSERT INTO fact VALUES (?, ?, ?, ?, ?)", told)
        wrong, ready = _canary(monkeypatch, desk)
        if name == "apart":
            assert "canary RED: SGLN" in wrong and ready == "", "a store in pence passed the check"
            continue
        assert (wrong, ready) == ("", f"canary green: 1 lines agree on {FRI}")
        lived = rehearse.lived(desk, MON, MON + ROUND)
        assert lived.faults == () and lived.sent == (ID,), "\n".join(lived.told)
        assert lived.stopped == (), "the check halted the desk"


def test_prices_are_collected_for_the_session_just_ended_and_the_monday_check_reads_them(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """22 Dec: the night's run asked the vendors for the session before the one just ended, so the
    morning's check had no second price of the day it judged."""
    scripted(monkeypatch, accepts=ID, fills=False)
    desk, _ = _desk(tmp_path / "desk", IITU=DIP, AAPL=DIP, SMGB=DIP)
    _kept(tmp_path, {ln.symbol: "600" for ln in LINES if ln.venue == "US"}, pence=1)
    asked = _vendors(tmp_path, datetime(2026, 11, 13, 22, 15, tzinfo=UTC), FRI)
    assert max(asked) == str(FRI), f"the night asked for {sorted(set(asked))}"
    assert _canary(monkeypatch, desk) == ("", f"canary green: 9 lines agree on {FRI}")
    lived = rehearse.lived(desk, MON, MON + ROUND)
    assert lived.faults == () and lived.sent == (ID,), "\n".join(lived.told)


def test_the_rehearsals_name_a_scene_for_both_of_decembers_price_faults() -> None:
    """Each of the two is named beside its own scene, and the A-GATE's mark is still met."""
    here = f"tests/unit/{Path(__file__).name}"
    named = {fault.number: fault.scene for fault in rehearse.DECEMBER if fault.scene}
    missing = [n for n, scene in SCENES.items() if named.get(n) != f"{here}::{scene}"]
    assert missing == [], f"faults with no rehearsal named: {missing}, {len(named)} of 18 lived"
    assert rehearse.main() == 0
