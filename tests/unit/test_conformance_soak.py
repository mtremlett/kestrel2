"""The conformance soak: a round of one share, many a day, each its own line."""

from __future__ import annotations

import csv
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import pytest
import test_paper
from test_conformance import (
    FX,
    HOME,
    ISF,
    MON,
    SPY,
    STAMP,
    VUAG,
    _plan,
    _run,
    _run_soak,
    _today,
    _world,
)

from desk import bars, conformance, conformance_tape, paper
from desk.orders import Refused
from desk.spans import Five


def test_the_tape_keeps_no_copy_of_the_runs_moved_holding_check() -> None:
    assert not hasattr(conformance_tape, "moved")
    assert hasattr(conformance, "_moved")


def test_two_rounds_of_a_day_send_distinct_ids_and_both_are_recorded_and_a_desk_round_refuses(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _world(monkeypatch)
    assert _run_soak(tmp_path, MON, "london") == 0
    _run_soak(tmp_path, MON + timedelta(hours=1), "london")
    first, second = sorted((tmp_path / "conformance").glob("trades-london-*.csv"))
    ids = [path.read_text(encoding="utf-8") for path in (first, second)]
    assert "conf1lse1005" in ids[0] and "conf1lse1105" in ids[1]
    assert "conf1lse1105" not in ids[0] and "conf1lse1005" not in ids[1]
    assert _run_soak(tmp_path, MON.replace(hour=8, minute=10), "london") == 0
    assert "a desk round runs 08:00-08:30" in capsys.readouterr().out.splitlines()[-1]
    with (tmp_path / "conformance" / conformance_tape.LEDGER).open(encoding="utf-8") as kept:
        rows = list(csv.reader(kept))
    assert [row[0] for row in rows[1:]][:2] == [
        MON.isoformat(),
        (MON + timedelta(hours=1)).isoformat(),
    ]
    assert len(rows) == 4 and tuple(rows[0]) == conformance_tape.HEAD
    assert rows[1][2].endswith(f"Its line drawn by seed {int(MON.timestamp())}.")


def test_a_seed_draws_the_same_line_again_and_its_draws_reach_every_plain_line(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run = _plan(monkeypatch)  #: no seed: the line that traded the most money, VUAG
    drawn = {
        s: conformance.plan([ISF, VUAG], SPY, MON.date(), FX, STAMP, HOME, seed=s)
        for s in range(12)
    }
    assert {plan.second.line for plan in drawn.values()} == {ISF, VUAG}
    assert drawn[7] == conformance.plan([VUAG, ISF], SPY, MON.date(), FX, STAMP, HOME, seed=7)
    assert run.second.line == VUAG


def test_a_line_trading_under_its_sized_stop_is_never_drawn(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """IB1T, 3 Dec: sized at the session-before close, its stop 4.109940 sat over its live 4.0324,
    so the run's own buy was refused (or, unseen, sold at once). Such a line is never drawn: the
    plan draws another, and with none left it names the one refusal."""
    run = _plan(monkeypatch)  #: VUAG traded the most money; its stop is 99, from Friday's 110
    under = Five(MON.replace(minute=0), *(Decimal(98),) * 4, 1)  #: VUAG now trades at 98

    def store(_path: Path, line: object, _since: object, _until: object) -> tuple[Five, ...]:
        return (under,) if line == VUAG else _today(line)  # type: ignore[arg-type]

    monkeypatch.setattr(bars, "five", store)
    drawn = conformance.plan([ISF, VUAG], SPY, MON.date(), FX, STAMP, HOME)
    assert run.second.line == VUAG and drawn.second.line == ISF
    for seed in range(12):
        plan = conformance.plan([ISF, VUAG], SPY, MON.date(), FX, STAMP, HOME, seed=seed)
        assert plan.second.line == ISF
    with pytest.raises(Refused, match="VUAG trades at 98, at or under the stop of 99"):
        conformance.plan([VUAG], SPY, MON.date(), FX, STAMP, HOME)


def test_an_account_read_that_gets_no_end_keeps_what_the_broker_did_send_with_its_times(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """14 Dec 09:30: a read of 30 s with no end left nothing to say which part was missing; now a
    broker that sends its holdings and stops leaves them, each with its time, beside the record."""
    _world(monkeypatch)
    held, sent, tp = [*test_paper.HELD], list[bytes](), test_paper
    wire = tp._wire(tp.HELLO, tp.ACCOUNTS, tp.NEXT, held, tp.ENDS[0]).getvalue()
    monkeypatch.setattr(paper, "dial", lambda talk, _w=0: talk(tp._Silent(wire), sent.append))
    with pytest.raises(TimeoutError):
        _run(tmp_path, MON, "london")
    (kept,) = (tmp_path / "conformance").glob("silence-london-*.txt")
    said = [line.split(" ", 1) for line in kept.read_text().splitlines()]
    assert [m for _, m in said][-2:] == ["|".join(held), "62|1"] and ":" in said[0][0]
    assert sum(b"61" + bytes([0]) in x for x in sent) == 1  # one ask, never two
