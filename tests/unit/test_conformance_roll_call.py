"""THE ROLL CALL (his 22 Dec, RB-579): one clean order test a market a day, next after the desk's
first round; a second try when it was not clean; one more after the order code changed."""

from __future__ import annotations

import csv
from datetime import UTC, datetime, time, timedelta
from pathlib import Path

import pytest
from test_conformance import MON, _run_soak, _world

from desk import conformance, gateway, paper
from desk import conformance_tape as tape

DAY = datetime(2026, 12, 22, 9, 30, tzinfo=UTC)  #: a Tuesday, London's roll call
LONDON_ROUNDS_BY = time(9, 12)  #: December's first rounds of London were on the record by 09:11


def _ran(root: Path, at: datetime, ending: str = "", code: str = tape.ORDER_CODE) -> None:
    """A London run as it leaves the disk: its tape, its end mark and its ledger line."""
    root.mkdir(exist_ok=True)
    record = root / f"trades-london-{at:%Y%m%d-%H%M}.csv"
    record.write_text("at\n")
    tape.tape_end(record).write_text(code)
    said = conformance.DONE.format("london", 8, 8, "ISF", record) + ending
    tape._kept(root, at, "london", said)


def _begins(root: Path, now: datetime, market: str = "london") -> bool:
    """Whether a run may begin now; one that may not is all well (code 0)."""
    barred = conformance._barred(root, market, now, paper.Door(conformance.CLIENT))
    assert barred is None or barred[0], barred
    return barred is None


@pytest.fixture(autouse=True)
def _ready(monkeypatch: pytest.MonkeyPatch) -> None:
    ready = gateway.Known(gateway.State.READY, "ready")
    monkeypatch.setattr(gateway, "known", lambda *_, **__: ready)


def test_no_run_begins_before_the_desks_first_round_of_its_market(tmp_path: Path) -> None:
    fives = [DAY.replace(hour=8, minute=0) + timedelta(minutes=5 * n) for n in range(108)]
    assert min(t for t in fives if _begins(tmp_path, t)).time() == time(9, 30) > LONDON_ROUNDS_BY
    assert min(t for t in fives if _begins(tmp_path, t, "us")).time() == time(15, 0)


def test_one_clean_run_is_the_days_only_one_and_the_broker_is_not_asked_again(
    tmp_path: Path,
) -> None:
    _ran(tmp_path, DAY)
    asked = list[int]()

    def booked() -> tuple[str, ...]:
        asked.append(1)
        return ()

    later = DAY + timedelta(hours=2)
    barred = conformance._barred(tmp_path, "london", later, paper.Door(1), booked)
    assert barred == (True, "CONFORMANCE london: nothing done, today's run is made, clean.")
    assert not asked and _begins(tmp_path, later.replace(hour=15), "us")  #: its own count
    assert _begins(tmp_path, DAY + timedelta(days=1)), "each morning has its own"


@pytest.mark.parametrize("ending", [" FAILED: a sale.", tape.PART.format("a buy", "a sale")])
def test_a_run_not_clean_is_tried_once_more_and_no_third_time(tmp_path: Path, ending: str) -> None:
    _ran(tmp_path, DAY, ending)
    assert _begins(tmp_path, DAY + timedelta(minutes=5))
    _ran(tmp_path, DAY + timedelta(minutes=5), ending)
    assert not _begins(tmp_path, DAY + timedelta(minutes=10))


def test_changed_order_code_is_owed_one_more_run_and_never_a_fourth(tmp_path: Path) -> None:
    _ran(tmp_path, DAY, code="the code before")
    assert _begins(tmp_path, DAY + timedelta(hours=1)), "the order code changed since"
    _ran(tmp_path, DAY + timedelta(hours=1))
    assert not _begins(tmp_path, DAY + timedelta(hours=2)), "its one run is made, clean"
    _ran(tmp_path, DAY + timedelta(hours=2), code="another")
    (tape.tape_end(tmp_path / "trades-london-20261222-1030.csv")).write_text("the one before")
    assert not _begins(tmp_path, DAY + timedelta(hours=3)), "three a day, no more (his 18 Dec)"


def test_a_soaks_own_run_ends_the_markets_day(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    broker = _world(monkeypatch)
    assert _run_soak(tmp_path, MON, "london") == 0
    sent = broker.submitted()
    assert sent and _run_soak(tmp_path, MON + timedelta(minutes=5), "london") == 0
    with (tmp_path / conformance.ROOT / tape.LEDGER).open(encoding="utf-8") as kept:
        assert "today's run is made, clean" in list(csv.reader(kept))[-1][2]
    assert broker.submitted() == sent, "an order of a second run went"


def test_a_day_whose_run_was_begun_is_never_said_as_a_market_with_none(tmp_path: Path) -> None:
    # RB-632: 22 Dec 13:03, "no UK run begun for 243 minutes", its three runs made by 09:00
    _ran(tmp_path, DAY)
    assert "FAULT" not in tape.told(tmp_path, DAY + timedelta(hours=4))
    late = tape.told(tmp_path, DAY + timedelta(days=1, minutes=30))
    assert "no UK run begun for 30 minutes" in late
